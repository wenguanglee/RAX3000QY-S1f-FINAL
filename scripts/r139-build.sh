#!/usr/bin/env bash
# Single build entry shared by A (base), B (plus) and C (packages).
set -euo pipefail
umask 022
cd "$(dirname "$0")/.."
mode=${1:?base/plus/packages}
case "$mode" in base|plus|packages) ;; *) exit 2;; esac
test ! -e r139-out && test ! -e r141-pool || { echo "Use clean tree"; exit 2; }
profile=r141
export WITH_POOL=${WITH_POOL:-true}
if [[ $mode == packages ]]; then profile=r139; export WITH_POOL=false; fi
export R141_POOL=$WITH_POOL
jobs=${JOBS:-4}
[[ $jobs =~ ^[1-9][0-9]*$ ]]
# Test the package and image gates before spending time on the toolchain.
if [[ $mode != packages && ${GITHUB_ACTIONS:-} == true ]]; then
  bash tests/r150/run.sh
  bash tests/r152/run.sh
fi
# Shared precheck already ran make check/setup once in the workflow.
sha256sum -c configs/r139-base.sha256
python3 scripts/r139.py check base
# Prefetch all historical 130 inputs with the R138 profile, then restore Base.
bash scripts/r139-adapter.sh prefetch "$mode"
sha256sum -c configs/r139-base.sha256
python3 "scripts/$profile.py" apply "$mode"
make -C source defconfig
python3 "scripts/$profile.py" check "$mode"
# Download dependencies of the current (Base/Plus/packages) configuration.
make -C source download -j8
bash scripts/r139-adapter.sh download-extra "$mode"
bash scripts/r139-adapter.sh lock "$mode" pre
if [[ $mode == packages ]]; then
  # This old OpenWrt tree does not pull tools/toolchain/target via package/compile.
  make -C source -j"$jobs" tools/compile toolchain/compile target/compile
  make -C source -j"$jobs" package/compile
  bash scripts/r139-adapter.sh collect-ipk "$mode"
else
  make -C source -j"$jobs"
  make verify
  python3 "scripts/$profile.py" manifest "$mode"
  bash scripts/r139-adapter.sh collect-images "$mode"
  python3 scripts/r141.py identity "$mode"
  # Legacy A artifact compatibility: relative basenames verified inside r139-out.
  cp FIRMWARE_SHA256SUMS r139-out/FIRMWARE_SHA256SUMS
  (cd r139-out && sha256sum -c FIRMWARE_SHA256SUMS)
fi
python3 "scripts/$profile.py" check "$mode"
bash scripts/r139-adapter.sh lock "$mode" post
if [[ $WITH_POOL == true ]]; then python3 scripts/r141.py catalog "$mode"; fi
test -d r139-out
test -n "$(find r139-out -type f -print -quit)"
test -z "$(find r139-out -type l -print -quit)"
printf 'SOURCE_COMMIT=%s\nPROFILE=%s\nCONFIG_SHA256=%s\nSIGNATURE_MODE=%s\nBUILD_RUN=%s\nLAB_ONLY=1\n' \
  "$(git rev-parse HEAD)" "$mode" "$(sha256sum source/.config | cut -d' ' -f1)" \
  "${SIGNATURE_MODE:-ephemeral-build-key}" "${GITHUB_RUN_NUMBER:-NA}" > r139-out/BUILD_INFO.txt
(cd r139-out && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS && sha256sum -c SHA256SUMS)
echo "R139_OK $mode"
