#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 022
jobs=${JOBS:-4}
[[ $jobs =~ ^[1-9][0-9]*$ ]] || { echo "JOBS must be a positive integer" >&2; exit 2; }
exec make -j"$jobs" all
