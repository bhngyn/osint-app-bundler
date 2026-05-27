#!/usr/bin/env python3
"""Launcher HTTP server for the OSINT Toolkit bundler.

Serves the static launcher UI from this directory and exposes a small JSON API
that shells out to `bin/bundle-cli` for everything Docker-related.

Endpoints:
    GET  /                       -> index.html
    GET  /<static-file>          -> file from this directory
    GET  /api/status             -> { apps: { capsule: {...}, ... } }
    POST /api/setup/<app>        -> streams `bundle-cli setup <app>` stdout (text/plain chunked)
    POST /api/start/<app>        -> { ok, message }
    POST /api/stop/<app>         -> { ok, message }
    POST /api/update/<app>       -> streams `bundle-cli update <app>` stdout
    GET  /api/check-updates      -> { apps: { capsule: { current, latest, update_available }, ... } }
    POST /api/quit               -> shuts the server down (used by the "Quit" button)
"""

from __future__ import annotations

import json
import os
import shutil
import socketserver
import subprocess
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
LAUNCHER_DIR = ROOT / "launcher"
ASSETS_DIR = ROOT / "assets"
BUNDLE_CLI = ROOT / "bin" / "bundle-cli"


def _port_label(app: dict) -> str:
    if app["kind"] == "docker":
        ports = app.get("docker", {}).get("ports", [])
        if ports:
            host = ports[0].split(":")[0]
            return f"localhost:{host}"
    if app["kind"] == "static-html":
        return "static file"
    return ""

HOST = "127.0.0.1"
PORT = int(os.environ.get("OSINT_LAUNCHER_PORT", "7878"))


class LauncherHandler(SimpleHTTPRequestHandler):
    server_version = "OSINTLauncher/0.1"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(LAUNCHER_DIR), **kwargs)

    def log_message(self, fmt, *args):
        sys.stderr.write("[launcher] " + (fmt % args) + "\n")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path.startswith("/api/"):
            self._handle_api_get(path)
            return
        if path.startswith("/assets/"):
            return self._serve_asset(path)
        return super().do_GET()

    def _serve_asset(self, path: str):
        # Map /assets/<file> to bundler-root/assets/<file>. Defends against ".." escapes.
        rel = path[len("/assets/"):]
        target = (ASSETS_DIR / rel).resolve()
        try:
            target.relative_to(ASSETS_DIR.resolve())
        except ValueError:
            self._send_json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "bad path"})
            return
        if not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "asset not found"})
            return
        # Content-type guess from suffix.
        ext = target.suffix.lower()
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".png": "image/png",
            ".svg": "image/svg+xml",
        }.get(ext, "application/octet-stream")
        body = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        path = urlsplit(self.path).path
        if not path.startswith("/api/"):
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "not found"})
            return
        self._handle_api_post(path)

    def _handle_api_get(self, path: str):
        if path == "/api/status":
            self._stream_cli_json(["status"])
        elif path == "/api/check-updates":
            self._stream_cli_json(["check-updates"])
        elif path == "/api/apps":
            self._send_registry()
        else:
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "unknown endpoint"})

    def _send_registry(self):
        try:
            data = json.loads((ROOT / "apps.json").read_text())
        except Exception as e:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(e)})
            return
        # Strip private/comment fields and expose just what the UI needs.
        public_apps = []
        for app in data.get("apps", []):
            public_apps.append({
                "name": app["name"],
                "label": app.get("label", app["name"]),
                "description": app.get("description", ""),
                "kind": app["kind"],
                "open_url": app.get("open_url", ""),
                "port_label": _port_label(app),
                "asset": app.get("static_html", {}).get("asset"),
            })
        self._send_json(HTTPStatus.OK, {"apps": public_apps})

    def _handle_api_post(self, path: str):
        parts = path.strip("/").split("/")
        if len(parts) == 2 and parts[1] == "quit":
            self._send_json(HTTPStatus.OK, {"ok": True, "message": "shutting down"})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if len(parts) == 3 and parts[1] in {"start", "stop"}:
            action, app = parts[1], parts[2]
            self._run_cli_blocking([action, app])
            return
        if len(parts) == 3 and parts[1] in {"setup", "update"}:
            action, app = parts[1], parts[2]
            self._stream_cli([action, app])
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "unknown endpoint"})

    def _run_cli_blocking(self, args: list[str]):
        if not BUNDLE_CLI.exists():
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": f"bundle-cli not found at {BUNDLE_CLI}"})
            return
        proc = subprocess.run(
            [str(BUNDLE_CLI), *args],
            capture_output=True,
            text=True,
            cwd=str(ROOT),
        )
        ok = proc.returncode == 0
        self._send_json(
            HTTPStatus.OK if ok else HTTPStatus.INTERNAL_SERVER_ERROR,
            {
                "ok": ok,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "returncode": proc.returncode,
            },
        )

    def _stream_cli_json(self, args: list[str]):
        """Run `bundle-cli <args>` and proxy its JSON stdout back as application/json."""
        if not BUNDLE_CLI.exists():
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": f"bundle-cli not found at {BUNDLE_CLI}"})
            return
        proc = subprocess.run(
            [str(BUNDLE_CLI), *args],
            capture_output=True,
            text=True,
            cwd=str(ROOT),
        )
        if proc.returncode != 0:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "stderr": proc.stderr, "stdout": proc.stdout})
            return
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "non-JSON output from bundle-cli", "stdout": proc.stdout})
            return
        self._send_json(HTTPStatus.OK, data)

    def _stream_cli(self, args: list[str]):
        """Run `bundle-cli <args>` and stream stdout to the client line-by-line as text/plain."""
        if not BUNDLE_CLI.exists():
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": f"bundle-cli not found at {BUNDLE_CLI}"})
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        proc = subprocess.Popen(
            [str(BUNDLE_CLI), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            cwd=str(ROOT),
        )
        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                try:
                    self.wfile.write(line.encode("utf-8"))
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    proc.terminate()
                    return
        finally:
            proc.wait()
            try:
                self.wfile.write(f"\n[exit {proc.returncode}]\n".encode("utf-8"))
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _send_json(self, status: HTTPStatus, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)


class ThreadingServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    if not shutil.which("docker"):
        print("[launcher] WARNING: `docker` not found on PATH. The Docker-backed apps won't work until Docker Desktop is installed and running.", file=sys.stderr)
    with ThreadingServer((HOST, PORT), LauncherHandler) as httpd:
        url = f"http://{HOST}:{PORT}/"
        print(f"[launcher] serving at {url}")
        if os.environ.get("OSINT_LAUNCHER_OPEN", "1") != "0":
            threading.Timer(0.5, lambda: webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[launcher] shutting down")


if __name__ == "__main__":
    main()
