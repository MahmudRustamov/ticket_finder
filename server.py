"""Small HTTP health server that runs the ticket monitor beside it."""
import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ticket_finder.config import BASE, load_env


def handler_for(worker):
    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/health":
                self.send_error(404)
                return
            running = worker.poll() is None
            body = json.dumps({"status": "ok" if running else "stopped"}).encode()
            self.send_response(200 if running else 503)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return HealthHandler


def main():
    load_env()
    if not os.getenv("TELEGRAM_BOT_TOKEN", "").strip() or not os.getenv("TELEGRAM_CHAT_ID", "").strip():
        raise ValueError("TELEGRAM_BOT_TOKEN va TELEGRAM_CHAT_ID kerak")
    port = int(os.getenv("PORT", "8000"))
    if not 1 <= port <= 65535:
        raise ValueError("PORT 1 dan 65535 gacha bo‘lishi kerak")
    host = os.getenv("HOST", "0.0.0.0")
    worker = subprocess.Popen([sys.executable, str(BASE / "bot.py")], cwd=BASE)
    try:
        with ThreadingHTTPServer((host, port), handler_for(worker)) as server:
            print(f"Health server: http://{host}:{port}/health", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                print("Server to‘xtatildi", flush=True)
    finally:
        if worker.poll() is None:
            worker.terminate()
            try:
                worker.wait(timeout=10)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        print(str(exc).splitlines()[0], file=sys.stderr)
        raise SystemExit(1) from None
