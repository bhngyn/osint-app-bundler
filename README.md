# OSINT Toolkit

A bundle of OSINT tools delivered as a single folder. Currently includes Capsule (web-evidence capture), Search Maker (Arabic Boolean query composer), and Overpass Styler (KML styling) — but the bundler is designed to grow: dropping a fourth or fifth tool in is a config edit, not a code change.

## Requirements

- macOS on Apple Silicon (M1 / M2 / M3 / M4).
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running.
- Internet access (for the first-time "Set up" buttons and for updates).

## Install

1. Copy the unzipped `OSINT-Toolkit/` folder anywhere you like — your `~/Applications/`, `~/Desktop/`, wherever.
2. Open Terminal in that folder and run:
   ```sh
   ./install.sh
   ```
   This clears the macOS quarantine flag, sets executable bits, and verifies Docker.
3. Double-click `launch.command`. Terminal opens, the launcher starts, and your browser opens to the local UI.

## Day-to-day use

The launcher shows one card per bundled app:

- **First time you use Capsule or Overpass Styler**, click **Set up <app>** — the launcher streams the `docker pull` output so you can see progress.
- After setup, the button becomes **Launch <app>** — clicking it starts the container and opens the app in a new browser tab.
- **Search Maker** runs entirely in your browser; no setup, no Docker.
- The **Stop** button on each card stops the container without removing it. Your data persists.

## Updating

Click **Check for updates** in the launcher. Any apps with a newer version available show an **Update** button:

- Docker apps: pulls the new image, restarts the container, your data persists.
- Search Maker: replaces the bundled HTML file.

The pinned version per app is stored in `manifest.json` next to this README.

## Where your data lives

| What | Where |
|------|-------|
| Capsule captures | `~/Documents/OSINT-Toolkit/capsule/` |
| Capsule config | `~/Library/Application Support/OSINT-Toolkit/capsule/config/` |
| Overpass Styler database + uploads | `~/Library/Application Support/OSINT-Toolkit/overpass-styler/` |
| Search Maker | nothing — fully in-browser |

Containers are named `osint-capsule` and `osint-overpass-styler` so they don't collide with any standalone copies of the same tools you may already have.

## Troubleshooting

- **`launch.command` won't open** — right-click → Open the first time, or run `./install.sh` first to clear the quarantine flag.
- **"Docker isn't on your PATH"** — install Docker Desktop and start it; wait for "Docker is running" before re-launching.
- **Update check fails** — usually a transient GitHub / GHCR network blip. Try again.
- **Browser tab opens but page won't load** — give the container ~5 seconds to bind the port, then refresh.

## For maintainers

Project context, registry schema, and how to add new bundled apps: see [CLAUDE.md](CLAUDE.md).
