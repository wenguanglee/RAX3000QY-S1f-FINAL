#!/usr/bin/env bash
# Shared pinned-input and overlay precheck for A/B/C. Runs once per workflow.
set -euo pipefail
cd "$(dirname "$0")/.."
mode=${1:-base}
case "$mode" in base|plus|packages) ;; *) exit 2;; esac

chmod +x source/scripts/feeds source/files/sbin/sysupgrade \
  source/files/lib/upgrade/platform.sh source/files/lib/upgrade/nand.sh
# R138 reference .config SHA256: 5ed879ddfed90c7991ad6bf433b78ac007dd720e32e68c95a477b97afa9963a6
echo "98fb124a8eb61871acf773575960342b8d69f14bae7b1402d3ed907533a2dcff  source/.config" | sha256sum -c -
echo "4577878813345393ce6f4a3e221e97559973bf0c55da3f954032cfcec4f84c71  source/files/sbin/sysupgrade" | sha256sum -c -
echo "db7c9cdb6b6ffb4932fbcc56fd1b6c9f57e281d57f610148b292428daee15584  source/files/lib/upgrade/platform.sh" | sha256sum -c -
echo "9292c0ea7cb76186ad74fd9457bea5d57ab03b221df80e73d1afb9aab2262bbe  source/files/lib/upgrade/nand.sh" | sha256sum -c -
echo "5ed186ff7740655597ccbbbedc1e8e111ca4565c1565a416a274c8cb94aa91b7  source/package/network/utils/iwinfo/patches/901-s1f-scan.patch" | sha256sum -c -
grep -q 'getScanListFull' source/feeds/luci/modules/luci-mod-network/htdocs/luci-static/resources/view/network/wireless.js

# C must reject an empty selection before installing host dependencies or downloading.
if [[ "$mode" == packages ]]; then
  PYTHONPATH=scripts python3 -c 'from r139 import selection; print(selection("packages"))'
fi

make check
make setup
# Confirm setup left the Base config and all three lock files unchanged.
sha256sum -c configs/r139-base.sha256 configs/r138-reference.sha256 configs/r139-vendor.sha256
sha256sum configs/r139-extra.json
echo "PINNED_INPUTS_OK"
