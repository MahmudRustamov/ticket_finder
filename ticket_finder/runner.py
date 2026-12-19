"""Monitor configured journeys and send each availability alert once."""
import json
import os
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.sync_api import Error as BrowserError, sync_playwright

from .config import BASE, load_config
from .sources import check_bus, check_rail
from .telegram import telegram

LOCAL = ZoneInfo("Asia/Tashkent")


def browser_executable(playwright):
    configured = os.getenv("CHROMIUM_EXECUTABLE")
    if configured:
        return configured
    if Path(playwright.chromium.executable_path).exists():
        return None
    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    return str(chrome) if chrome.exists() else None


def active_offers(offers, watch, day, now):
    matches = {}
    for offer in offers:
        if watch.get("time") and watch["time"] != offer.departure:
            continue
        if watch.get("contains", "").casefold() not in offer.label.casefold():
            continue
        departure = datetime.combine(day, datetime.strptime(offer.departure, "%H:%M").time(), LOCAL)
        if offer.seats > 0 and departure > now:
            matches[offer.key] = offer
    return matches


def save_state(path, state):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False))
    temporary.replace(path)


def watch_label(watch):
    if watch.get("label"):
        return watch["label"]
    if watch["source"] == "train":
        return f'{watch["from"]} → {watch["to"]}'
    return "Avtoticket"


def poll_commands(token, chat_id, watches, state, state_path):
    updates = telegram(token, "getUpdates", {
        "offset": state.get("_telegram_offset", 0),
        "limit": 100,
        "timeout": 0,
        "allowed_updates": ["message"],
    })
    for update in updates:
        message = update.get("message", {})
        if str(message.get("chat", {}).get("id")) == str(chat_id):
            command = message.get("text", "").split(maxsplit=1)[0].split("@", 1)[0]
            if command in {"/start", "/status", "/help"}:
                journeys = [f"• {watch_label(watch)} · {day}"
                            for watch, day in watches.values()]
                text = ("✅ Bot ishlayapti.\nKuzatuvlar:\n" + "\n".join(journeys)
                        + "\nBo‘sh joy chiqsa, shu chatga xabar yuboraman.")
                telegram(token, "sendMessage", {"chat_id": chat_id, "text": text})
        state["_telegram_offset"] = update["update_id"] + 1
        save_state(state_path, state)


def monitor(args, token, chat_id):
    interval, watches = load_config(args.config)
    state_path = BASE / "state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() and not args.check else {}
    next_check = {key: 0 for key in watches}
    failures = {key: 0 for key in watches}
    next_command_poll = 0
    had_error = False
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=not args.headed, executable_path=browser_executable(playwright))
        for_context = browser.new_context(locale="ru-RU", timezone_id="Asia/Tashkent",
                                          viewport={"width": 1440, "height": 1000})
        for_context.set_default_timeout(15000)
        while watches:
            for key, (watch, day) in list(watches.items()):
                now = datetime.now(LOCAL)
                label = watch_label(watch)
                if day < now.date():
                    print(f"{label} · {day}: sana o‘tgan", flush=True)
                    del watches[key]
                    continue
                if time.monotonic() < next_check[key]:
                    continue
                page = for_context.new_page()
                try:
                    check = check_bus if watch["source"] == "bus" else check_rail
                    offers, url = check(page, watch, day)
                    available = active_offers(offers, watch, day, datetime.now(LOCAL))
                    print(f"{label} · {day}: {len(available)} ta taklifda bo‘sh joy", flush=True)
                    alerted = set(state.get(key, [])) & available.keys()
                    for offer_key, offer in available.items():
                        message = (f"🎟 Bo‘sh joy bor\n{label} · {day}\n"
                                   f"{offer.departure} · {offer.label}\n"
                                   f"{offer.seats} ta joy · {offer.price}\n{url}")
                        if args.check:
                            print(message, flush=True)
                        elif offer_key not in alerted:
                            telegram(token, "sendMessage", {"chat_id": chat_id, "text": message})
                            alerted.add(offer_key)
                            state[key] = sorted(alerted)
                            save_state(state_path, state)
                    if not args.check:
                        state[key] = sorted(alerted)
                        save_state(state_path, state)
                    failures[key] = 0
                except (BrowserError, OSError, ValueError) as exc:
                    had_error = True
                    failures[key] += 1
                    print(f"{label} · {day}: tekshiruv xatosi ({str(exc).splitlines()[0]})", flush=True)
                finally:
                    page.close()
                delay = min(interval * (2 ** min(failures[key], 4)), max(interval, 1800))
                next_check[key] = time.monotonic() + delay
            if args.check or not watches:
                break
            if time.monotonic() >= next_command_poll:
                try:
                    poll_commands(token, chat_id, watches, state, state_path)
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    print(f"Telegram buyruqlari: {str(exc).splitlines()[0]}", flush=True)
                next_command_poll = time.monotonic() + 5
            wake_at = min(min(next_check[key] for key in watches), next_command_poll)
            time.sleep(max(0.1, wake_at - time.monotonic()))
    return int(args.check and had_error)


