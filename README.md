# Network System Health Checker
Lightweight Python watchdog that pings critical hosts, samples endpoint resources, and emails the IT team the moment something drifts out of policy.

---

## Why IT Teams Use It
- Early warnings before users open tickets: CPU, RAM, disk, and host reachability are checked every few minutes.
- Drop-in deployment: copy the repo to any Windows workstation or server and let Task Scheduler keep it running.
- Config driven: everything lives in `config.json` and `.env`, so no code changes are needed per device.
- Inbox friendly: alerts are plain text, so the entire on-call distribution list can react quickly.

---

## Feature Snapshot
| Area | What Happens |
| --- | --- |
| Host reachability | ICMP ping per target; failures roll into the same alert bundle. |
| Local metrics | CPU (1-second sample), physical memory percent, and system drive usage via `psutil`. |
| Logging | Timestamped entries in `system_health.log` plus live console output. |
| Alerting | SMTP with STARTTLS; uses `.env` secrets and can point to a shared mailbox. |
| Scheduling | `schedule` re-runs the job every `check_interval_minutes`; `run_checker.bat` plus Task Scheduler keep it alive after reboot. |

See `Demo-Screenshots/` for sample console output.

---

## Repository Map
```
NetworkSystemHealthChecker/
|-- network_system_health_checker.py   # Core monitoring + alert loop
|-- config.json                        # Targets, thresholds, interval, log path
|-- .env.example                       # Template for SMTP + alert flags
|-- requirements.txt                   # psutil, schedule, python-dotenv
|-- run_checker.bat                    # Windows helper for Task Scheduler
|-- system_health.log                  # Generated log file (gitignored)
`-- Demo-Screenshots/                  # Optional visuals for presentations
```

---

## Prerequisites
- Windows 10/11 or Windows Server with Python 3.12 (other versions work, but 3.12 is what this repo ships with).
- Outbound SMTP account (Gmail, O365, etc.). For Gmail, enable 2FA and create an App Password.
- ICMP reachability between the monitoring box and your target hosts.

---

## Quick Start (PowerShell)
```powershell
git clone <repo-url> NetworkSystemHealthChecker
cd NetworkSystemHealthChecker
python -m venv .venv
. .venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python network_system_health_checker.py
```
Keep the session open; the scheduler keeps re-running every configured interval.

---

## Configuration

### `config.json`
```json
{
  "targets": [
    { "name": "Google DNS", "host": "8.8.8.8" },
    { "name": "Cloudflare DNS", "host": "1.1.1.1" },
    { "name": "Localhost", "host": "127.0.0.1" },
    { "name": "Finance Laptop", "host": "192.0.2.1" }
  ],
  "thresholds": {
    "cpu_percent": 85,
    "memory_percent": 85,
    "disk_percent": 90
  },
  "log_file": "system_health.log",
  "check_interval_minutes": 5
}
```
- Add as many targets as needed; each host is pinged once per interval.
- Tune the thresholds per device type (servers vs. workstations).
- Point `log_file` to a network share if you centralize logs.

### `.env`
```
ALERTS_ENABLED=True
ALERT_EMAIL_TO=it-alerts@company.com
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=alerts@company.com
SMTP_PASS=<app_password>
SMTP_FROM=Network Health Bot <alerts@company.com>
```
- Use a shared mailbox or distro list so the whole team sees alerts.
- Set `ALERTS_ENABLED=False` while testing to avoid spamming production inboxes.

---

## Running Options

### Manual (quick spot checks)
```powershell
. .venv\Scripts\Activate.ps1
python network_system_health_checker.py
```

### Automatic (recommended)
1. Adjust `run_checker.bat` paths if the project lives elsewhere.
2. Open Task Scheduler and choose **Create Task**.
3. Trigger: **At log on** (or **At startup** for servers).
4. Action: `cmd.exe /c "run_checker.bat"` with **Start in** pointing to the repo.

After that, every logon automatically launches the watcher in the background.

---

## Testing Alerts
1. Leave a bogus host (for example `192.0.2.1`) in the target list to force a DOWN alert.
2. Temporarily set thresholds super low:
   ```json
   "thresholds": { "cpu_percent": 1, "memory_percent": 1, "disk_percent": 1 }
   ```
3. Run the script; you should get an email with subject `System Health Alert`.
4. Restore production thresholds once verified.

---

## Log Output
`system_health.log` holds every ping, metric sample, and alert:
```
2025-10-29 21:14:26 | --- Health check @ 21:14:26 ---
2025-10-29 21:14:26 | [PING] Google DNS (8.8.8.8) -> UP
2025-10-29 21:14:26 | [PING] Finance Laptop (192.0.2.1) -> DOWN
2025-10-29 21:14:26 | [RESOURCES] CPU=92.0% | MEM=88.1% | DISK=91.3%
2025-10-29 21:14:27 | [ALERT] CPU high... | Unreachable hosts: Finance Laptop (192.0.2.1)
```
Forward this log to your SIEM or ticketing system if you need centralized evidence.

---

## Troubleshooting Cheatsheet
- **No emails:** Verify `ALERTS_ENABLED=True`, SMTP credentials, firewall egress on port 587, and that the host clock is accurate for TLS.
- **All pings fail:** Confirm ICMP is allowed; Windows firewalls often block it by default on desktops.
- **Task never fires:** Double-check the Task Scheduler **Start in** path and that the `.venv` exists on that machine.
- **Noisy alerts:** Increase thresholds or add consecutive-failure logic before sending emails (quick enhancement idea).

---

## Resume Pitch
> Built and deployed a Python-based monitoring agent that pings critical hosts, samples endpoint resources, and emails the on-call distribution list within seconds of outages or resource spikes, reducing mean time to detection across managed PCs without buying another tool.

Ship it to a workstation, wire up the distro mailbox, and start getting ahead of tickets.
