#!/usr/bin/env bash
# Build the distributable zip for the OSINT Toolkit bundler.
#
# Produces: build/dist/OSINT-Toolkit-<version>.zip
#
# Version source (in order of preference):
#   1. $VERSION environment variable
#   2. `git describe --tags --dirty` if inside a git checkout
#   3. "dev"
#
# The zip is a folder of scripts (no .app bundle) so it skirts macOS Gatekeeper.
# Colleagues unzip → ./install.sh → double-click launch.command.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST="$ROOT/build/dist"

if [[ -n "${VERSION:-}" ]]; then
  VER="$VERSION"
elif git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  VER="$(git -C "$ROOT" describe --tags --dirty --always 2>/dev/null || echo dev)"
else
  VER="dev"
fi

STAGE="$DIST/stage-$$"
NAME="OSINT-Toolkit"
OUT="OSINT-Toolkit-${VER}.zip"

cleanup() { rm -rf "$STAGE"; }
trap cleanup EXIT

echo "==> staging at $STAGE/$NAME (version $VER)"
mkdir -p "$STAGE/$NAME"

# Files & directories to include. Everything else (.git, build/, node_modules, etc.)
# is excluded by enumerating exactly what ships.
INCLUDE=(
  README.md
  CLAUDE.md
  launch.command
  install.sh
  manifest.json
  apps.json
  launcher
  bin
  assets
)

for item in "${INCLUDE[@]}"; do
  if [[ ! -e "$ROOT/$item" ]]; then
    echo "warn: missing $item — skipped" >&2
    continue
  fi
  cp -R "$ROOT/$item" "$STAGE/$NAME/"
done

# Strip dev / OS gunk that may have leaked into copied subtrees.
find "$STAGE/$NAME" -name ".DS_Store" -delete
find "$STAGE/$NAME" -type d -name "__pycache__" -prune -exec rm -rf {} +

# Ensure executable bits survive (cp -R preserves them, but be defensive).
chmod +x \
  "$STAGE/$NAME/launch.command" \
  "$STAGE/$NAME/install.sh" \
  "$STAGE/$NAME/bin/bundle-cli" \
  "$STAGE/$NAME/bin/lib/registry.py"

mkdir -p "$DIST"
rm -f "$DIST/$OUT"

echo "==> zipping → $DIST/$OUT"
( cd "$STAGE" && zip -q -r "$DIST/$OUT" "$NAME" )

echo "==> done: $DIST/$OUT  ($(du -h "$DIST/$OUT" | awk '{print $1}'))"
