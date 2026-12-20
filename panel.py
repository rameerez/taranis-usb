# SPDX-License-Identifier: GPL-3.0-or-later
"""One local, same-origin control panel. Never serve build files or device identifiers."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import secrets
import time
import webbrowser

from calibration import apply, encode, joystick, load, snapshot


def serve(open_browser=True):
    token = secrets.token_urlsafe(24)
    base = Path(__file__).resolve().parent
    html = (base / "panel.html").read_bytes().replace(
        b"/* APP_JS */", (base / "panel.js").read_bytes()
    )
    saved = load()
    current = saved
    last_access = time.monotonic()

    class Panel(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(4)
            super().setup()

        def log_message(self, *_):
            pass

        def respond(self, code, payload):
            content = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8" if isinstance(payload, bytes)
                             else "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; "
                             "base-uri 'none'; form-action 'none'")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if self.headers.get("Host") == host and self.path == "/":
                self.respond(200, html)
            else:
                self.respond(404, {})

        def do_POST(self):
            nonlocal current, saved, last_access
            if (self.headers.get("Host") != host or self.headers.get("Origin") != origin
                    or self.headers.get("X-Local-Session") != token):
                return self.respond(403, {})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 <= size <= 4096:
                    return self.respond(413, {})
                raw = self.rfile.read(size)
                last_access = time.monotonic()
                if self.path == "/state":
                    state = snapshot(device)
                elif self.path in ("/preview", "/save", "/revert"):
                    config = saved if self.path == "/revert" else json.loads(raw)
                    if not isinstance(config, dict) or set(config) != set(saved):
                        raise ValueError("Invalid profile keys.")
                    encode(config, 1)
                    state = apply(device, config, save=self.path == "/save")
                    current = config
                    if self.path == "/save":
                        saved = current
                else:
                    return self.respond(404, {})
                return self.respond(200, dict(**state, profile=current, unsaved=current != saved))
            except (TypeError, ValueError, OSError) as exc:
                return self.respond(400, dict(error=str(exc)))

    with joystick() as device, HTTPServer(("127.0.0.1", 0), Panel) as server:
        server.timeout = 1
        host = f"127.0.0.1:{server.server_port}"
        origin = f"http://{host}"
        url = f"{origin}/#{token}"
        apply(device, saved)
        print(f"Open {url}\nCtrl-C closes the panel. Keep your simulator disarmed.", flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            while time.monotonic() - last_access < 600:
                server.handle_request()
        except KeyboardInterrupt:
            pass
        finally:
            if current != saved:
                apply(device, saved)
