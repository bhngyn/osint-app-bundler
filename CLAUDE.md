# OSINT App Bundler

## What this is

A macOS bundler that wraps three OSINT tools into one folder colleagues can install and run. Brian distributes the folder via USB/Drive; colleagues unzip, double-click `launch.command`, and get a browser-based launcher with three buttons.

## Architecture

Four layers — the design is registry-driven so adding apps is a config change, not a code change:

- **Registry** — `apps.json` at the bundler root. The canonical list of bundled apps with their kind (`docker` | `static-html`), display metadata, runtime config (image, ports, env, volumes), and update source. Both the launcher UI and `bundle-cli` derive their behavior from this file.
- **Version pins** — `manifest.json` holds one pinned tag per app. Separate from the registry so updates do small surgical writes (`registry.py manifest-set <app> <ver>`).
- **Launcher UI** — `launcher/index.html` + `launcher/server.py` (Python `http.server` subclass). The UI is a single `<template>` cloned per app from `/api/apps`. The server also exposes `/api/status`, `/api/check-updates`, and POSTs that stream `bundle-cli` output back.
- **Orchestrator** — `bin/bundle-cli` (bash) + `bin/lib/registry.py` (Python helper for JSON / path / arg-building). All commands (`setup`, `start`, `stop`, `update`, `check-updates`) work generically on any app in the registry. Per-kind branches live in one place each.

The launcher server shells out to `bin/bundle-cli` for everything Docker-related. Don't reimplement Docker logic in Python.

## Adding a new app

1. Append an entry to `apps.json`. Required fields per kind:
   - `docker`: `image`, `container_name` (use the `osint-` prefix), `ports`, `env`, `volumes`, `update_source.{type:"ghcr", repo}`. Set a top-level `open_url`.
   - `static-html`: `static_html.asset` (filename inside `assets/`) and `update_source.{type:"github-release", repo, asset_pattern}`.
2. Add a starting pin in `manifest.json` (`"<app>": "latest"` is fine on first setup).
3. For Docker apps: ensure the source repo has the release CI in `.github/workflows/release.yml` so `ghcr.io/<repo>:<tag>` exists.
4. For static-html: ensure the source repo's release workflow attaches the asset to a GitHub Release.

That's it — the launcher card, the setup/start/stop buttons, the update check, and the manifest update all work without code changes.

If a brand-new `kind` is needed (e.g. a Node CLI, an Electron app), add a small branch in `bundle-cli` (`docker_status`/`docker_start`/... patterns) and a `renderXxx` in `launcher/app.js`. Everything else still flows through the registry.

## Constituent apps

| App | Source path | GitHub | Image / artifact | Port |
|-----|------------|--------|------------------|------|
| capsule | `/Users/brian/Documents/ytdlp` | `bhngyn/capsule` | `ghcr.io/bhngyn/capsule:<tag>` | 8080 |
| search-maker | `/Users/brian/Documents/search_maker_ar` | `bhngyn/search-maker` | `search_maker.html` GitHub release asset | n/a (static file) |
| overpass-styler | `/Users/brian/Documents/overpass-styler` | `bhngyn/overpass-styler` (to be created) | `ghcr.io/bhngyn/overpass-styler:<tag>` | 8000 |

## Locked constraints

- **macOS only, Apple Silicon (arm64) only.**
- **Folder of scripts**, not a `.app` bundle — sidesteps Gatekeeper / quarantine xattr.
- **Docker Desktop is assumed installed** on every colleague's machine.
- **Hybrid first-launch**: the zip is tiny; the launcher has explicit "Set up <App>" buttons that `docker pull` on demand with visible progress.
- **Initial install from USB/Drive; updates from internet** (GHCR + GitHub Releases).

## Conventions

**Container names**: `osint-<app>` — `osint-capsule`, `osint-overpass-styler`. Namespaced to avoid colliding with any standalone install of the same tool a colleague might also have (e.g. Capsule's own `capsule` container).

**Data paths**:
- `~/Library/Application Support/OSINT-Toolkit/<app>/` — config + databases (SQLite for overpass-styler, config for capsule)
- `~/Documents/OSINT-Toolkit/<app>/` — user-visible artifacts (Capsule captures)

Both Capsule and Overpass-Styler already read env vars (`CAPSULE_DOWNLOADS_DIR`, `CAPSULE_CONFIG_DIR`, `OVERPASS_STYLER_DATA_DIR`) — the bundler sets these via `docker run -e`. No code changes in the constituent apps to relocate data.

**Semver**: tags are `vMAJOR.MINOR.PATCH`. `bin/lib/semver.sh` does proper numeric comparison; don't lexsort.

## Update flow

1. Brian tags a new release in a constituent repo (e.g. `git tag v1.5.0 && git push --tags`).
2. The repo's GitHub Actions workflow builds + publishes:
   - For Docker apps: `ghcr.io/bhngyn/<app>:v1.5.0` (and `:latest`).
   - For search-maker: attaches `dist/search_maker.html` to the GitHub Release.
3. Colleague clicks "Check for updates" in the launcher.
   - Docker apps: `bundle-cli` hits GHCR's anonymous tags API.
   - search-maker: `bundle-cli` hits GitHub Releases API.
4. Per-app "Update" button: pulls image / downloads asset, swaps container or replaces file, rewrites `manifest.json`.

The bundler itself is only re-distributed when the launcher code changes — constituent app updates flow through the per-app pipelines.

## Out of scope

- Code signing / notarization (chose folder-of-scripts instead).
- Windows, Linux, Intel Macs.
- Offline-only colleagues (a setup button assumes internet at first launch).
- Auto-update of the bundler itself (Brian re-distributes the zip when launcher logic changes).

## Implementation order

See [the approved plan](/Users/brian/.claude/plans/please-plan-and-walk-federated-pumpkin.md) for the phased rollout. Current state: scaffold + search-maker integration first; Docker apps second; release CI last.
