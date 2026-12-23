#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
umask 022
check() {
  [[ $EUID -ne 0 ]] || { echo 'Use an ordinary Linux user' >&2; return 1; }
  [[ "$PWD" != *[[:space:]]* ]] || { echo 'Build path contains whitespace' >&2; return 1; }
  for c in make gcc g++ git curl tar python3 awk sed sha256sum; do command -v "$c" >/dev/null || { echo "missing $c" >&2; return 1; }; done
  for f in source/Makefile source/.config dl.json dirs.txt feeds_links.txt scripts/verify_dl.py scripts/verify_firmware.py; do test -s "$f"; done
}
case "${1:-}" in
  check) check; df -h . ;;
  setup)
    check
    python3 scripts/r138-prepare.py
    ;;
  dl)
    python3 scripts/verify_dl.py
    ;;
  verify)
    python3 scripts/verify_firmware.py
    ;;
  *) exit 2 ;;
esac
