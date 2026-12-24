#!/usr/bin/env python3
"""Only edits the checkout's source/.config. Never runs git, signs or flashes."""
import argparse, hashlib, json, os, re
from pathlib import Path
cfg=Path("source/.config")
params=json.loads(Path("configs/r139.json").read_text())
groups=params["groups"]
excluded=re.compile(params["exclude"])
def need(v,msg):
    if not v: raise SystemExit(msg)
def parse(s):
    out={}
    for line in s.splitlines():
        m=re.fullmatch(r"CONFIG_PACKAGE_([^= ]+)=(y|m)",line)
        if m:
            need(m[1] not in out,"duplicate "+m[1])
            out[m[1]]=m[2]
    return out
def selection(mode):
    if mode=="base": keys,extra=[],[]
    elif mode=="plus": keys,extra=params["plus"],params.get("plus_extra",[])
    else: keys,extra=[g for g in groups if os.getenv("PICK_"+g.upper(),"false")=="true"],[]
    need(mode!="packages" or keys,"Choose at least one group")
    return {p:("m" if mode=="packages" else "y") for g in keys for p in groups[g]} | {p:"y" for p in extra}
def edit(s,want):
    keys={k for k in parse(s) if excluded.fullmatch(k)} | set(want)
    out=[]
    for l in s.splitlines():
        m=re.fullmatch(r"(?:# )?CONFIG_PACKAGE_([^= ]+)(?:=.*| is not set)",l)
        if not m or m[1] not in keys: out.append(l)
    for p in sorted(keys):
        out.append("CONFIG_PACKAGE_"+p+"="+want[p] if p in want else "# CONFIG_PACKAGE_"+p+" is not set")
    return "\n".join(out)+"\n"
def validate(active,mode,want):
    wrong={p:active.get(p,"n") for p,v in want.items() if active.get(p)!=v}
    need(not wrong,"Kconfig selection mismatch "+str(wrong))
    if mode=="packages":
        need(not any(v=="y" and excluded.fullmatch(k) for k,v in active.items()),"optional package pulled into base")
    else:
        unexpected=[p for p in active if excluded.fullmatch(p) and p not in want]
        need(not unexpected,"unexpected packages, check reverse dependencies "+str(unexpected))
def main():
    a=argparse.ArgumentParser()
    a.add_argument("action",choices=["apply","check","manifest","audit"])
    a.add_argument("mode",choices=["base","plus","packages"])
    args=a.parse_args()
    need(not cfg.is_symlink() and cfg.is_file(),"missing config")
    s=cfg.read_text()
    if args.action=="audit":
        print("Selected optional packages", {p:v for p,v in parse(s).items() if excluded.fullmatch(p)})
        return
    want=selection(args.mode)
    print("PROFILE",args.mode,"REQUESTED",want)
    if args.action=="apply":
        cfg.write_text(edit(s,want))
        return
    validate(parse(s),args.mode,want)
    print("CONFIG_OK",hashlib.sha256(cfg.read_bytes()).hexdigest())
    if args.action=="manifest":
        need(args.mode!="packages","IPK mode requires IPK control checks")
        files=list(Path("source/bin/targets/ipq50xx/arm").glob("*cmcc*rax3000q*.manifest"))
        need(len(files)==1,"expected exactly one target manifest")
        installed={l.split()[0]:"y" for l in files[0].read_text().splitlines() if l.strip()}
        validate(installed,args.mode,want)
        print("MANIFEST_OK",files[0])
if __name__=="__main__":main()
