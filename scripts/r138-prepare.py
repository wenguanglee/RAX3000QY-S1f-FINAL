"""Restore the pinned overlay and feed links without replacing user files."""
import hashlib,os,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"source"
def need(ok,msg):
    if not ok: raise SystemExit(str(msg))
def lines(name,n):
    a=[x for x in (ROOT/name).read_text(encoding="utf-8-sig").splitlines() if x.strip() and not x.lstrip().startswith("#")]
    need(len(a)==len(set(a))==n,name+" count")
    return a
def rel(raw,allow_dot=False):
    p=Path(raw)
    need(not p.is_absolute() and (p.parts or allow_dot) and ".." not in p.parts,raw)
    return p
def linkpair(line):
    items=re.split(r'\s+->\s+|\t+|\s+',line.strip(),maxsplit=1)
    need(len(items)==2,line)
    name,target=items
    return rel(name.removeprefix("source/")),target
def main():
    need(SRC.resolve()==SRC,SRC)
    config=SRC/".config"
    need(config.is_file() and not config.is_symlink(),config)
    print("CONFIG_PROFILE", "R139_BASE" if hashlib.sha256(config.read_bytes()).hexdigest()=="98fb124a8eb61871acf773575960342b8d69f14bae7b1402d3ed907533a2dcff" else "R135" if hashlib.sha256(config.read_bytes()).hexdigest()=="5ed879ddfed90c7991ad6bf433b78ac007dd720e32e68c95a477b97afa9963a6" else "CUSTOM_OR_CHANGED")
    dirs={SRC/"files"/rel(x.strip(),True) for x in lines("dirs.txt",54)}
    need(len(dirs)==54,"duplicate dirs")
    for d in dirs:
        need(d.resolve()==d,d)
        d.mkdir(parents=True,exist_ok=True)
        d.chmod(0o755)
    links={}
    for raw in lines("feeds_links.txt",1826):
        name,target=linkpair(raw)
        dest=SRC/"package/feeds"/name
        need(dest.parent.resolve()==dest.parent and not Path(target).is_absolute() and dest not in links,dest)
        need((dest.parent/target).resolve().is_relative_to(SRC),dest)
        links[dest]=target
        if os.path.lexists(dest):
            need(dest.is_symlink() and os.readlink(dest)==target,"link conflict: "+str(dest))
    for dest,target in links.items():
        if not dest.is_symlink():
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.symlink_to(target)
    for dest,target in links.items():
        need(dest.resolve(strict=True).is_relative_to(SRC) and os.readlink(dest)==target,dest)
    base=SRC/"package/feeds/luci/luci-base"
    need(base.is_symlink() and (base/"Makefile").is_file(),base)
    print("FEEDS_LINKS_RESTORED",len(links))
    print("OVERLAY_DIRS_OK",len(dirs))
if __name__=="__main__": main()
