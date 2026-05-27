#!/usr/bin/env bash
# Double-click this file to start the OSINT Toolkit launcher.
# macOS opens .command files in Terminal — the launcher will start and open
# your default browser to the local UI. Close the Terminal window to quit.

set -e

cd "$(dirname "${BASH_SOURCE[0]}")"

if ! command -v docker >/dev/null 2>&1; then
  cat <<'EOF' >&2

  Docker isn't on your PATH.

  This toolkit needs Docker Desktop installed and running. Once it's installed,
  open Docker Desktop, wait for it to say "Docker is running," then double-click
  launch.command again.

  Get it from: https://www.docker.com/products/docker-desktop/

EOF
  read -r -p "Press Return to close this window…"
  exit 1
fi

PY="${OSINT_PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "python3 not found. Install the Xcode Command Line Tools: xcode-select --install" >&2
  read -r -p "Press Return to close this window…"
  exit 1
fi

chmod +x bin/bundle-cli 2>/dev/null || true

echo
echo "Starting OSINT Toolkit launcher…"
echo "Quit by closing this Terminal window or pressing Control-C."
echo

exec "$PY" launcher/server.py
