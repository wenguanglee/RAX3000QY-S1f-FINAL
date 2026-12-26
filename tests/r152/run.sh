#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
sh -n source/files/lib/upgrade/platform.sh
python3 -B tests/r152/test_layout.py
python3 -B tests/r152/test_metadata.py
python3 -B tests/r152/test_pair.py
echo R152_OFFLINE_OK
