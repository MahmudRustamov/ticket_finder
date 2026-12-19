"""Telegram Bot API access."""
import json
import socket
import ssl
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def tls_context():
    paths = ssl.get_default_verify_paths()
    if paths.cafile or (paths.openssl_cafile and Path(paths.openssl_cafile).is_file()):
        return ssl.create_default_context()
    system_bundle = Path("/etc/ssl/cert.pem")
    if system_bundle.is_file():
        return ssl.create_default_context(cafile=str(system_bundle))
    return ssl.create_default_context()


def telegram(token, method, payload):
    request = Request(f"https://api.telegram.org/bot{token}/{method}",
                      data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=15, context=tls_context()) as response:
            reply = json.load(response)
    except HTTPError as exc:
        if exc.code == 401:
            raise ValueError("Telegram tokeni noto‘g‘ri yoki bekor qilingan (HTTP 401)") from None
        if exc.code == 409:
            raise ValueError("Telegram so‘rovi band: botda webhook yoki boshqa getUpdates ishlayapti (HTTP 409)") from None
        raise ValueError(f"Telegram HTTP {exc.code}") from None
    except TimeoutError:
        raise ValueError("Telegramga ulanish vaqti tugadi; internetni tekshiring") from None
    except URLError as exc:
        if isinstance(exc.reason, socket.gaierror):
            raise ValueError("api.telegram.org topilmadi; DNS yoki internetni tekshiring") from None
        if isinstance(exc.reason, ssl.SSLError):
            raise ValueError("Telegram TLS ulanishida xato; tizim va tarmoq sozlamalarini tekshiring") from None
        if isinstance(exc.reason, TimeoutError):
            raise ValueError("Telegramga ulanish vaqti tugadi; internetni tekshiring") from None
        raise ValueError("Telegramga bog‘lanib bo‘lmadi; internet yoki proxy sozlamalarini tekshiring") from None
    if not reply.get("ok"):
        raise ValueError("Telegram so‘rovni qabul qilmadi")
    return reply["result"]


