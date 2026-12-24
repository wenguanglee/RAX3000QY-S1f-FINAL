#!/usr/bin/env bash
# Repository-specific adapter: R138 130-item prefetch + R139 extra locked inputs.
set -euo pipefail
declare -A EXTRA_PKG_MAP=(
  ["go1.4-bootstrap-20171003.tar.gz"]="package/feeds/packages/golang"
  ["go1.19.13.src.tar.gz"]="package/feeds/packages/golang"
  ["binutils-2.35.1.tar.xz"]="package/devel/binutils"
  ["argp-standalone-1.3.tar.gz"]="package/libs/argp-standalone"
  ["c-ares-1.18.1.tar.gz"]="package/feeds/packages/c-ares"
  ["cJSON-1.7.15.tar.gz"]="package/feeds/packages/cjson"
  ["elfutils-0.180.tar.bz2"]="package/libs/elfutils"
  ["frp-0.51.2.tar.gz"]="package/feeds/packages/frp"
  ["iproute2-5.11.0.tar.xz"]="package/network/utils/iproute2"
  ["ipset-7.6.tar.bz2"]="package/network/utils/ipset"
  ["jansson-2.13.1.tar.bz2"]="package/libs/jansson"
  ["libnftnl-1.1.8.tar.bz2"]="package/libs/libnftnl"
  ["linux-5.10.10.tar.xz"]="package/network/utils/bpftools"
  ["mosquitto-2.0.15.tar.gz"]="package/feeds/packages/mosquitto"
  ["smartdns-43.tar.gz"]="package/feeds/packages/smartdns"
)
cd -- "$(dirname -- "$0")/.."
mode=${2:-base}
phase=${3:-post}
extra_needed() {
python3 - "$1" <<'PY'
import json,os,sys
from pathlib import Path
mode=sys.argv[1]
emap=json.loads(Path("configs/r139-extra-map.json").read_text())
needed=set()
if mode=="plus":
    for g in json.loads(Path("configs/r139.json").read_text())["plus"]:
        needed.update(emap.get(g,[]))
    needed.update(emap.get("plus",[]))
elif mode=="packages":
    for g in json.loads(Path("configs/r139.json").read_text())["groups"]:
        if os.getenv("PICK_"+g.upper(),"false")=="true":
            needed.update(emap.get(g,[]))
print(" ".join(sorted(needed)))
PY
}
case "$1" in
prefetch)
  # Prefetch the historical 130 inputs with the pinned R138 reference config,
  # then restore the caller's config (Base/Plus/packages) on every exit path.
  # Never call root `make download` here to avoid recursion into this script.
  (
    tmp=$(mktemp)
    cp source/.config "$tmp"
    trap 'cp "$tmp" source/.config; rm -f "$tmp"' EXIT
    python3 scripts/r138-bundles.py
    cp configs/r138-reference.config source/.config
    make -C source download -j8
    bash scripts/r138-stage.sh dl
  )
  ;;
download-extra)
  mode=${2:-base}
  for n in $(extra_needed "$mode"); do
    [[ -f source/dl/$n ]] && continue
    pkg=${EXTRA_PKG_MAP[$n]:-}
    [[ -n "$pkg" ]] || { echo "EXTRA_NO_PKG_MAP $n" >&2; exit 2; }
    make -C source "$pkg/download"
  done
  echo "EXTRA_DOWNLOAD_OK $mode"
  ;;
lock)
  bash scripts/r138-stage.sh dl
  python3 - "$mode" "$phase" <<'PY'
import hashlib,json,sys
from pathlib import Path
mode,phase=sys.argv[1:]
if phase not in ("pre","post"): raise SystemExit("bad phase "+phase)
base=json.loads(Path("dl.json").read_text())
extra=json.loads(Path("configs/r139-extra.json").read_text())
emap=json.loads(Path("configs/r139-extra-map.json").read_text())
assert len(base)==130 and not set(base)&set(extra)
pins={**base,**extra}
dl=Path("source/dl")
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""): h.update(b)
    return h.hexdigest()
for p in dl.iterdir():
    if p.name == "go-mod-cache" and p.is_dir() and not p.is_symlink(): continue
    if p.name.startswith(".") and p.is_file() and p.stat().st_size==0: continue
    if p.is_symlink() or not p.is_file() or p.name not in pins:
        raise SystemExit("REVIEW UNPINNED INPUT "+p.name)
    if sha(p)!=pins[p.name]: raise SystemExit("bad digest "+p.name)
missing=[n for n in base if not (dl/n).is_file()]
if missing: raise SystemExit("R138_INPUTS_MISSING "+",".join(missing))
needed=set()
if mode=="plus":
    cfg=Path("source/.config").read_text()
    for g in json.loads(Path("configs/r139.json").read_text())["plus"]:
        needed.update(emap.get(g,[]))
    needed.update(emap.get("plus",[]))
elif mode=="packages":
    import os
    params=json.loads(Path("configs/r139.json").read_text())
    for g in params["groups"]:
        if os.getenv("PICK_"+g.upper(),"false")=="true":
            needed.update(emap.get(g,[]))
for n in sorted(needed):
    p=dl/n
    if not p.is_file(): raise SystemExit("R139_EXTRA_MISSING "+n)
    if sha(p)!=extra[n]: raise SystemExit("R139_EXTRA_BAD_HASH "+n)
print("LOCK_OK",mode,phase,"base",len(base),"extra_present",
      sum((dl/n).is_file() for n in extra),"extra_required",len(needed))
PY
  ;;
collect-images)
  dir=source/bin/targets/ipq50xx/arm
  mkdir -p r139-out
  for suffix in factory.ubi sysupgrade.bin; do
    images=("$dir"/*cmcc*rax3000q*-nand-"$suffix")
    [[ ${#images[@]} == 1 && -s ${images[0]} && ! -L ${images[0]} ]]
    cp "${images[0]}" r139-out/
  done
  manifests=("$dir"/*cmcc*rax3000q*.manifest)
  [[ ${#manifests[@]} == 1 && -s ${manifests[0]} && ! -L ${manifests[0]} ]]
  cp "${manifests[0]}" r139-out/
  ;;
collect-ipk)
  python3 scripts/r139-collect.py
  ;;
*) exit 2 ;;
esac
