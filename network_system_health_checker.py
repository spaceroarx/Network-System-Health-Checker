import json
import os
import platform
import smtplib
import subprocess
import time
import socket
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


import psutil
import schedule
from dotenv import load_dotenv

# ---------- Load config and environment ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
LOG_PATH_DEFAULT = os.path.join(BASE_DIR, "system_health.log")

load_dotenv(os.path.join(BASE_DIR, ".env"))  # optional; .env may not exist yet

def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    # defaults
    cfg.setdefault("thresholds", {"cpu_percent": 85, "memory_percent": 85, "disk_percent": 90})
    cfg.setdefault("log_file", LOG_PATH_DEFAULT)
    cfg.setdefault("check_interval_minutes", 5)
    cfg.setdefault("targets", [])
    return cfg

CONFIG = load_config()

# Env flags
ALERTS_ENABLED = os.getenv("ALERTS_ENABLED", "False").lower() == "true"
ALERT_EMAIL_TO = os.getenv("ALERT_EMAIL_TO", "")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_FROM = os.getenv("SMTP_FROM", SMTP_USER or "alerts@example.com")

# ---------- Logging helper ----------
def log_line(message: str):
    line = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | {message}"
    print(line)
    try:
        with open(CONFIG["log_file"], "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception as e:
        print(f"LOG WRITE ERROR: {e}")

# ---------- Email helper ----------
def send_email_alert(subject: str, body: str) -> bool:
    if not ALERTS_ENABLED:
        log_line("[EMAIL] ALERTS_ENABLED is False; skipping email.")
        return False
    missing = [k for k, v in {
        "ALERT_EMAIL_TO": ALERT_EMAIL_TO,
        "SMTP_HOST": SMTP_HOST,
        "SMTP_USER": SMTP_USER,
        "SMTP_PASS": SMTP_PASS,
    }.items() if not v]
    if missing:
        log_line(f"[EMAIL] Missing settings in .env: {', '.join(missing)}")
        return False

    try:
        msg = MIMEMultipart()
        msg["From"] = SMTP_FROM
        msg["To"] = ALERT_EMAIL_TO
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)
        log_line("[EMAIL] Alert sent successfully.")
        return True
    except Exception as e:
        log_line(f"[EMAIL] Failed to send alert: {e}")
        return False

# ---------- Networking ----------
def ping_host(host: str, timeout_ms: int = 1000) -> bool:
    system = platform.system().lower()
    try:
        if "windows" in system:
            cmd = ["ping", "-n", "1", "-w", str(timeout_ms), host]
        else:
            timeout_s = max(int(timeout_ms / 1000), 1)
            cmd = ["ping", "-c", "1", "-W", str(timeout_s), host]
        result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return result.returncode == 0
    except Exception as e:
        log_line(f"PING ERROR for {host}: {e}")
        return False

# ---------- System checks ----------
def check_system_resources():
    cpu = psutil.cpu_percent(interval=1.0)
    mem = psutil.virtual_memory().percent
    disk = psutil.disk_usage(os.path.abspath(os.sep)).percent
    return {"cpu": cpu, "memory": mem, "disk": disk}

# ---------- Main check ----------
def run_checks():
    t = datetime.now().strftime("%H:%M:%S")
    log_line(f"--- Health check @ {t} ---")

    down_hosts = []
    # 1) Ping targets
    for target in CONFIG["targets"]:
        name = target.get("name", target.get("host", "unknown"))
        host = target["host"]
        alive = ping_host(host)
        status = "UP" if alive else "DOWN"
        log_line(f"[PING] {name} ({host}) -> {status}")
        if not alive:
            down_hosts.append(f"{name} ({host})")

    # 2) System utilization
    th = CONFIG["thresholds"]
    res = check_system_resources()
    log_line(f"[RESOURCES] CPU={res['cpu']}% | MEM={res['memory']}% | DISK={res['disk']}%")

    # Build alerts
    alerts = []
    if res["cpu"] >= th.get("cpu_percent", 85):
        alerts.append(f"CPU high: {res['cpu']}% >= {th.get('cpu_percent')}%")
    if res["memory"] >= th.get("memory_percent", 85):
        alerts.append(f"Memory high: {res['memory']}% >= {th.get('memory_percent')}%")
    if res["disk"] >= th.get("disk_percent", 90):
        alerts.append(f"Disk high: {res['disk']}% >= {th.get('disk_percent')}%")
    if down_hosts:
        alerts.append("Unreachable hosts: " + ", ".join(down_hosts))

    if alerts:
        log_line("[ALERT] " + " | ".join(alerts))
        subject = "⚠️ System Health Alert"
        body = (
            f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            + "\n".join(f"- {a}" for a in alerts)
            + "\n\nThis message was sent by NetworkSystemHealthChecker."
        )
        send_email_alert(subject, body)
    else:
        log_line("[OK] All metrics within thresholds; all hosts reachable.")

# ---------- Scheduler ----------
def main():
    interval = int(CONFIG.get("check_interval_minutes", 5))
    log_line(f"Loaded config: interval={interval} min, targets={len(CONFIG['targets'])}, log={CONFIG['log_file']}")
    if ALERTS_ENABLED:
        log_line(f"Email alerts: ON → {ALERT_EMAIL_TO}")
    else:
        log_line("Email alerts: OFF")
    # Run once at startup
    run_checks()
    # Schedule subsequent runs
    schedule.every(interval).minutes.do(run_checks)
    log_line("Scheduler started.")
    while True:
        schedule.run_pending()
        time.sleep(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log_line("Shutting down (KeyboardInterrupt).")
