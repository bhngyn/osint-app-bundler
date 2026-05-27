#!/usr/bin/env bash
# Tiny semver helper. Strips a leading "v" and compares numerically.
# Usage: semver_gt "$a" "$b"  -> returns 0 (true) if a > b, else 1.

semver_normalize() {
  local v="${1#v}"
  v="${v%%[-+]*}"  # drop pre-release / build metadata
  echo "$v"
}

semver_gt() {
  local a b
  a="$(semver_normalize "$1")"
  b="$(semver_normalize "$2")"
  [[ "$a" == "$b" ]] && return 1
  # use sort -V (version sort) — available on macOS via coreutils-less BSD sort.
  # BSD sort doesn't support -V; use a manual numeric comparison instead.
  local IFS=.
  local -a A=($a) B=($b)
  local i max=${#A[@]}
  (( ${#B[@]} > max )) && max=${#B[@]}
  for ((i=0; i<max; i++)); do
    local ai="${A[i]:-0}"
    local bi="${B[i]:-0}"
    # strip any non-numeric leftovers
    ai="${ai//[!0-9]/}"; ai="${ai:-0}"
    bi="${bi//[!0-9]/}"; bi="${bi:-0}"
    if (( ai > bi )); then return 0; fi
    if (( ai < bi )); then return 1; fi
  done
  return 1
}
