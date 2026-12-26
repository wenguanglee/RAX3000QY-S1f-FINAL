#!/usr/bin/env bash
# No downloads, router access, or modifications to source/.config.
set -euo pipefail
cd "$(dirname "$0")/../.."
python3 -B tests/r150/test_make.py
python3 -B tests/r150/test_driver.py
python3 -B tests/r150/test_pool.py
echo "R150_OFFLINE_OK"
