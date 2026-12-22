import json
import os
import socket
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError
from zoneinfo import ZoneInfo

from ticket_finder.config import load_config, load_env
from ticket_finder.runner import active_offers, poll_commands, save_state
from ticket_finder.sources import Offer, bus_offers, rail_offers
from ticket_finder.telegram import telegram


class ConfigTests(unittest.TestCase):
    def test_example_watch_is_valid(self):
        interval, watches = load_config(Path("watches.json"))
        self.assertEqual(interval, 60)
        self.assertEqual(len(watches), 2)

    def test_bus_url_with_accidental_trailing_space_is_normalized(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "watches.json"
            path.write_text(json.dumps({"watches": [{
                "source": "bus", "url": "https://avtoticket.uz/trips/1/2/2026-12-20 "
            }]}))
            _, watches = load_config(path)
            watch, _ = next(iter(watches.values()))
            self.assertEqual(watch["url"], "https://avtoticket.uz/trips/1/2/2026-12-20")

    def test_env_loads_credentials_without_overwriting_shell(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("TELEGRAM_BOT_TOKEN=file-token\nTELEGRAM_CHAT_ID='123'\n")
            with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "shell-token"}, clear=True):
                load_env(path)
                self.assertEqual(os.environ["TELEGRAM_BOT_TOKEN"], "shell-token")
                self.assertEqual(os.environ["TELEGRAM_CHAT_ID"], "123")


class OffersTests(unittest.TestCase):
    def test_only_future_matching_available_offers_are_alerted(self):
        day = date(2026, 12, 19)
        now = datetime(2026, 12, 19, 15, 0, tzinfo=ZoneInfo("Asia/Tashkent"))
        offers = [
            Offer("early", "Ekonom", "14:00", 2, "100"),
            Offer("empty", "Ekonom", "16:00", 0, "100"),
            Offer("other", "Lyuks", "16:00", 3, "200"),
            Offer("ready", "Ekonom", "16:00", 2, "100"),
        ]
        self.assertEqual(list(active_offers(offers, {"contains": "ekonom"}, day, now)), ["ready"])

    def test_provider_rows_are_parsed(self):
        bus = bus_offers([["Reys", "16:00\n2026-12-19", "Model", "2", "100"]])
        train = rail_offers([["16:00", "Poyezd", "7", False, ["Ekonom", "3", "200"]]])
        self.assertEqual((bus[0].departure, bus[0].seats), ("16:00", 2))
        self.assertEqual((train[0].key, train[0].seats), ("16:00|7|Ekonom", 3))

    def test_unavailable_train_does_not_hide_later_seats(self):
        offers = rail_offers([
            ["14:48", "Poyezd", "302З", True, []],
            ["21:12", "Poyezd", "082Ф", False, ["Kupe", "1", "200"]],
        ])
        self.assertEqual([offer.key for offer in offers], ["21:12|082Ф|Kupe"])

    def test_state_is_written(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            save_state(path, {"journey": ["seat"]})
            self.assertEqual(json.loads(path.read_text()), {"journey": ["seat"]})
            self.assertFalse(path.with_suffix(".tmp").exists())


class TelegramTests(unittest.TestCase):
    def test_dns_error_is_explained_without_token(self):
        with patch("ticket_finder.telegram.urlopen", side_effect=URLError(socket.gaierror(8, "no host"))):
            with self.assertRaisesRegex(ValueError, "DNS") as caught:
                telegram("secret-token", "getUpdates", {})
        self.assertNotIn("secret-token", str(caught.exception))

    def test_start_replies_once_and_remembers_update(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            state = {}
            watches = {"bus": ({"source": "bus", "label": "Toshkent → Denov"}, date(2026, 12, 19))}
            with patch("ticket_finder.runner.telegram") as api:
                api.side_effect = [[{"update_id": 7, "message": {
                    "chat": {"id": 123}, "text": "/start"}}], {"message_id": 1}]
                poll_commands("token", "123", watches, state, path)
            self.assertEqual(state["_telegram_offset"], 8)
            self.assertIn("Bot ishlayapti", api.call_args_list[1].args[2]["text"])
            self.assertEqual(json.loads(path.read_text())["_telegram_offset"], 8)


if __name__ == "__main__":
    unittest.main()
