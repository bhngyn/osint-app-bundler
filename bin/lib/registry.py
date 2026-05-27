#!/usr/bin/env python3
"""Registry + manifest helper for bundle-cli.

bundle-cli is mostly a thin bash dispatcher; everything that involves
JSON parsing, path expansion, or constructing docker arguments lives here.

Usage examples (run by bundle-cli, not directly):
    registry.py list                          # newline-separated app names
    registry.py get <app>                     # full registry entry as JSON
    registry.py kind <app>                    # 'docker' | 'static-html'
    registry.py docker-args <app>             # one arg per line, ready for: docker run "$@"
    registry.py docker-image-ref <app>        # ghcr.io/.../<app>:<pinned-version>
    registry.py docker-container <app>        # container name
    registry.py asset-path <app>              # absolute path to the static-html asset
    registry.py open-url <app>                # url to open in browser (or empty)
    registry.py ensure-volume-dirs <app>      # mkdir -p the host paths
    registry.py manifest-get <app>            # current pin (e.g. v1.2.3 or 'latest')
    registry.py manifest-set <app> <version>  # rewrite manifest.json
    registry.py update-source <app>           # JSON: { type, repo, ... }
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
APPS_PATH = ROOT / "apps.json"
MANIFEST_PATH = ROOT / "manifest.json"


def load_apps() -> list[dict]:
    return json.loads(APPS_PATH.read_text())["apps"]


def load_manifest() -> dict:
    if not MANIFEST_PATH.exists():
        return {"pins": {}}
    data = json.loads(MANIFEST_PATH.read_text())
    data.setdefault("pins", {})
    return data


def save_manifest(data: dict) -> None:
    # Preserve a stable key order: _comment first, then pins.
    out = {}
    if "_comment" in data:
        out["_comment"] = data["_comment"]
    out["pins"] = data.get("pins", {})
    MANIFEST_PATH.write_text(json.dumps(out, indent=2) + "\n")


def find_app(name: str) -> dict:
    for app in load_apps():
        if app["name"] == name:
            return app
    die(f"unknown app: {name}")


def die(msg: str, code: int = 2):
    print(f"registry: {msg}", file=sys.stderr)
    sys.exit(code)


def expand(path: str) -> str:
    return os.path.expanduser(os.path.expandvars(path))


def pinned_version(name: str) -> str:
    pins = load_manifest()["pins"]
    return pins.get(name, "latest")


# --- subcommand handlers ---------------------------------------------------

def cmd_list(_args):
    for app in load_apps():
        print(app["name"])


def cmd_get(args):
    print(json.dumps(find_app(args[0]), indent=2))


def cmd_kind(args):
    print(find_app(args[0])["kind"])


def cmd_open_url(args):
    print(find_app(args[0]).get("open_url", ""))


def cmd_docker_container(args):
    app = find_app(args[0])
    print(app["docker"]["container_name"])


def cmd_docker_image_ref(args):
    app = find_app(args[0])
    ver = pinned_version(app["name"])
    print(f"{app['docker']['image']}:{ver}")


def cmd_docker_args(args):
    """Print one argument per line for `docker run`. Caller mapfile-reads them."""
    app = find_app(args[0])
    d = app["docker"]
    out: list[str] = ["-d", "--name", d["container_name"]]
    for p in d.get("ports", []):
        out += ["-p", p]
    for k, v in d.get("env", {}).items():
        out += ["-e", f"{k}={v}"]
    for vol in d.get("volumes", []):
        host = expand(vol["host"])
        container = vol["container"]
        out += ["-v", f"{host}:{container}"]
    out += d.get("extra_args", [])
    ver = pinned_version(app["name"])
    out.append(f"{d['image']}:{ver}")
    for arg in out:
        print(arg)


def cmd_ensure_volume_dirs(args):
    app = find_app(args[0])
    if app["kind"] != "docker":
        return
    for vol in app["docker"].get("volumes", []):
        host = Path(expand(vol["host"]))
        host.mkdir(parents=True, exist_ok=True)


def cmd_asset_path(args):
    app = find_app(args[0])
    if app["kind"] != "static-html":
        die(f"{args[0]} is not a static-html app")
    print(ROOT / "assets" / app["static_html"]["asset"])


def cmd_manifest_get(args):
    print(pinned_version(args[0]))


def cmd_manifest_set(args):
    name, version = args[0], args[1]
    data = load_manifest()
    data["pins"][name] = version
    save_manifest(data)


def cmd_update_source(args):
    print(json.dumps(find_app(args[0])["update_source"]))


COMMANDS = {
    "list": cmd_list,
    "get": cmd_get,
    "kind": cmd_kind,
    "open-url": cmd_open_url,
    "docker-container": cmd_docker_container,
    "docker-image-ref": cmd_docker_image_ref,
    "docker-args": cmd_docker_args,
    "ensure-volume-dirs": cmd_ensure_volume_dirs,
    "asset-path": cmd_asset_path,
    "manifest-get": cmd_manifest_get,
    "manifest-set": cmd_manifest_set,
    "update-source": cmd_update_source,
}


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        die("usage: registry.py <command> [args...]")
    cmd = argv[1]
    if cmd not in COMMANDS:
        die(f"unknown command: {cmd}")
    COMMANDS[cmd](argv[2:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
