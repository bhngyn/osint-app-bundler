#!/usr/bin/env bash
# One-time setup helper. Safe to run multiple times.
#
# - Makes scripts executable
# - Removes the macOS quarantine xattr (so launch.command runs cleanly when
#   copied from a USB drive / download)
# - Creates the data directories the bundled apps will write to
# - Verifies Docker Desktop is reachable

set -e

cd "$(dirname "${BASH_SOURCE[0]}")"

echo "==> setting executable bits"
chmod +x launch.command install.sh bin/bundle-cli || true

if command -v xattr >/dev/null 2>&1; then
  echo "==> clearing macOS quarantine flag"
  xattr -dr com.apple.quarantine . 2>/dev/null || true
fi

echo "==> creating data directories"
mkdir -p "$HOME/Library/Application Support/OSINT-Toolkit"
mkdir -p "$HOME/Documents/OSINT-Toolkit"

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  echo "==> Docker is available."
else
  echo "==> Docker isn't running. Install Docker Desktop from https://www.docker.com/products/docker-desktop/ and start it before running launch.command."
fi

echo
echo "Ready. Double-click launch.command to start the toolkit."
