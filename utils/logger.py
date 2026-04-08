from datetime import datetime
from pathlib import Path

LOG_FILE = Path("logs/run_logs.txt")
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

def log(agent, message):
    line = f"[{datetime.now().strftime('%H:%M:%S')}] [{agent}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def log_separator(title):
    line = f"\n===== {title} =====\n"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line)

def close():
    pass