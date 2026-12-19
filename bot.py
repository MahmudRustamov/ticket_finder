"""Command line entry point for the ticket monitor."""
import argparse
import os
from pathlib import Path

if os.getenv("RENDER") == "true":
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "0")

from playwright.sync_api import Error as BrowserError

from ticket_finder.config import BASE, load_env
from ticket_finder.runner import monitor
from ticket_finder.telegram import telegram


def main():
    parser = argparse.ArgumentParser(description="Avtoticket va UzRailways joy kuzatuvchisi")
    parser.add_argument("--config", type=Path, default=BASE / "watches.json")
    parser.add_argument("--check", action="store_true", help="Bir marta tekshiradi va terminalga chiqaradi")
    parser.add_argument("--headed", action="store_true", help="Chromium oynasini ko‘rsatadi")
    parser.add_argument("--chat-id", action="store_true", help="Botga /start yozgan shaxsiy chat IDlarini ko‘rsatadi")
    args = parser.parse_args()
    try:
        load_env()
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
        if args.chat_id:
            if not token:
                raise ValueError("TELEGRAM_BOT_TOKEN kerak")
            updates = telegram(token, "getUpdates", {"allowed_updates": ["message"]})
            ids = {item["message"]["chat"]["id"] for item in updates
                   if item.get("message", {}).get("chat", {}).get("type") == "private"
                   and item["message"].get("text") == "/start"}
            if ids:
                print(*sorted(ids), sep="\n")
            else:
                print("Botga shaxsiy chatda /start yuboring.")
            return 0
        if not args.check and (not token or not chat_id):
            raise ValueError("TELEGRAM_BOT_TOKEN va TELEGRAM_CHAT_ID kerak")
        if not args.check:
            telegram(token, "getMe", {})
        return monitor(args, token, chat_id)
    except (BrowserError, OSError, ValueError, KeyError, TypeError) as exc:
        print(str(exc).splitlines()[0])
        return 1
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
