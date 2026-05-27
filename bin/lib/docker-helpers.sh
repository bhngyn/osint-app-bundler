#!/usr/bin/env bash
# Docker helpers used by bundle-cli.

docker_available() {
  command -v docker >/dev/null 2>&1 || return 1
  docker info >/dev/null 2>&1
}

container_exists() {
  local name="$1"
  docker ps -a --filter "name=^${name}$" --format '{{.Names}}' | grep -qx "$name"
}

container_running() {
  local name="$1"
  docker ps --filter "name=^${name}$" --format '{{.Names}}' | grep -qx "$name"
}

image_present() {
  local ref="$1"
  docker image inspect "$ref" >/dev/null 2>&1
}
