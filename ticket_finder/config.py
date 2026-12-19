"""Local settings and watch validation."""
import json
import os
from datetime import date, datetime
from pathlib import Path

from .sources import BUS_URL

BASE = Path(__file__).resolve().parent.parent


def load_env(path=BASE / ".env"):
    """Load simple KEY=VALUE settings without overwriting shell variables."""
    if not path.exists():
        return
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f".env {number}-qatorda KEY=VALUE bo‘lishi kerak")
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if key not in {"TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "CHROMIUM_EXECUTABLE", "HOST", "PORT"}:
            raise ValueError(f".env {number}-qatorda noma’lum sozlama: {key}")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(key, value)


def load_config(path):
    config = json.loads(path.read_text())
    interval = int(config.get("interval_seconds", 120))
    if interval < 60:
        raise ValueError("Tekshirish oralig‘ini kamida 60 soniya qiling")
    watches = {}
    for watch in config["watches"]:
        if not watch.get("enabled", True):
            continue
        kind = watch["source"]
        if kind == "bus":
            watch["url"] = watch["url"].strip()
            match = BUS_URL.fullmatch(watch["url"])
            if not match:
                raise ValueError("Avtoticket trips havolasi kerak")
            day = date.fromisoformat(match[1])
        elif kind == "train":
            day = date.fromisoformat(watch["date"])
            if not watch["from"].strip() or not watch["to"].strip():
                raise ValueError("Poyezd stansiyalarini kiriting")
        else:
            raise ValueError("source qiymati bus yoki train bo‘lishi kerak")
        if watch.get("time"):
            datetime.strptime(watch["time"], "%H:%M")
        key = json.dumps([kind, watch.get("url"), watch.get("from"), watch.get("to"),
                          day.isoformat(), watch.get("time"), watch.get("contains")],
                         ensure_ascii=False)
        watches[key] = (watch, day)
    if not watches:
        raise ValueError("Kamida bitta kuzatuvni yoqing")
    return interval, watches


