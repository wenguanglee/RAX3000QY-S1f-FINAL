"""Profile fragments, same-build IPK catalog, verified offline selection."""
import hashlib, json, os, re, runpy, shutil, sys
from pathlib import Path
from r150_wireguard import verify_ipk
from r139 import cfg, groups, params, excluded, edit, parse, selection, need
control = runpy.run_path(str(Path(__file__).with_name("r139-collect.py")))["control"]
out = Path("r139-out")
roots = {n for names in groups.values() for n in names}
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p, obj):
    p.write_text(json.dumps(obj, indent=2, sort_keys=True)+"\n")
def one(it):
    items = list(it)
    need(len(items)==1, "Expected one match: "+str(items))
    return items[0]
def profile(mode, step):
    need(mode in ("base","plus"), mode)
    want = dict.fromkeys(roots,"m") if os.getenv("WITH_POOL","true")=="true" else {}
    if mode=="plus":
        want.update(selection("plus"))
    for line in (Path("configs/base.extra").read_text()+"\n"+(Path("configs/plus.extra").read_text() if mode=="plus" else "")).splitlines():
        line=line.strip()
        if not line or line.startswith("#"): continue
        m=re.fullmatch(r"CONFIG_PACKAGE_([\w.+-]+)=([my])",line)
        need(m and m[1] not in want and not excluded.fullmatch(m[1]) and
             not m[1].startswith(("kernel","kmod-","base-files","busybox","libc")), "Invalid extra "+line)
        want[m[1]]=m[2]
    if step=="apply":
        cfg.write_text(edit(cfg.read_text(),want))
        return
    active=parse(cfg.read_text())
    for n,v in want.items(): need(active.get(n)==v,"Kconfig mismatch "+n+" expected "+v)
    required=parse(Path("configs/r141-core.config").read_text())
    for n,v in required.items(): need(active.get(n)==v,"core drift "+n)
    need("CONFIG_TARGET_ipq50xx_arm_DEVICE_cmcc_rax3000q=y" in cfg.read_text().splitlines(),"wrong board")
    installed={n for n,v in want.items() if v=="y"}
    def check(names):
        missing=installed-names
        bad={n for n in names-installed if excluded.fullmatch(n) or n in want}
        need(not missing and not bad,"missing=%s unexpected=%s"%(sorted(missing), sorted(bad)))
    check({n for n,v in active.items() if v=="y"})
    if step=="manifest":
        p=one(Path("source/bin/targets/ipq50xx/arm").glob("*cmcc*rax3000q*.manifest"))
        check({l.split()[0] for l in p.read_text().splitlines() if l.strip()})
    print("R141_OK",mode,step,sha(cfg))
def meta(p):
    c=control(p)
    data={k:c.get(k,"") for k in ("Package","Version","Architecture","Depends","Provides","Conflicts")}
    need(all(data[k] for k in ("Package","Version","Architecture")),str(p))
    return data
def kernel_check(m,abi):
    deps=[d.strip() for d in m["Depends"].split(",") if re.match(r"^\s*kernel(?:\s|\(|$)",d)]
    if m["Package"].startswith("kmod-"): need(deps, "no kernel dependency "+m["Package"])
    for d in deps:
        need(re.fullmatch(r"kernel\s*\(\s*=\s*"+re.escape(abi)+r"\s*\)",d),"ABI mismatch "+d+" vs "+abi)
def identity(mode):
    p=one(Path("source/bin/targets/ipq50xx/arm/packages").glob("kernel_*.ipk"))
    m=meta(p)
    need(m["Package"]=="kernel" and re.search(r"-[a-f0-9]{32}$",m["Version"]),"no kernel ABI")
    image=one(out.glob("*-sysupgrade.bin"))
    put(out/"identity.json",dict(profile=mode,kernel=m["Version"],arch=m["Architecture"],
        sysupgrade_sha256=sha(image),packages=parse(cfg.read_text())))
def catalog(mode):
    dest=Path("r141-pool")
    files={}
    for base in map(Path,("source/bin/packages","source/bin/targets/ipq50xx/arm/packages")):
        for p in base.rglob("*.ipk"):
            need(not p.is_symlink() and p.resolve().is_relative_to(base.resolve()),str(p))
            n=meta(p)["Package"]
            need(n not in files,"duplicate "+n)
            files[n]=p
    need(roots<=files.keys(),"Missing companion packages "+str(roots-files.keys()))
    kernel=meta(files["kernel"])
    abi=kernel["Version"]
    need(re.search(r"-[a-f0-9]{32}$",abi),"Missing kernel ABI "+abi)
    firmware=one(out.glob("*-sysupgrade.bin"))
    manifest=one(out.glob("*.manifest"))
    installed={l.split()[0]:l.split()[-1] for l in manifest.read_text().splitlines() if l.strip()}
    if 'kernel' in installed: need(installed["kernel"]==abi,"manifest kernel mismatch")
    # Keep the archive restricted to the dependency closure of selected roots.
    providers={}
    controls={n:meta(p) for n,p in files.items()}
    for n,m in controls.items():
        for a in m["Provides"].split(","):
            if a.strip(): providers.setdefault(a.split()[0],set()).add(n)
    todo=list(roots); keep={"kernel"}
    while todo:
        name=todo.pop()
        if name in keep:continue
        keep.add(name)
        for dep in controls[name]["Depends"].split(","):
            if not dep.strip():continue
            opts={x.strip().split()[0] for x in dep.split("|")}
            hits=opts & files.keys() or set().union(*(providers.get(k,set()) for k in opts))
            need(len(hits)==1,"review "+name+" -> "+dep)
            todo.extend(hits)
    files={k:files[k] for k in sorted(keep)}
    kernel_check(controls["kmod-wireguard"],abi)
    verify_ipk(files["kmod-wireguard"])
    dest.mkdir()
    index={}
    for n,p in files.items():
        m=meta(p)
        kernel_check(m,abi)
        need(m["Architecture"] in ("all","noarch",kernel["Architecture"]),"arch "+str(p))
        need(not (dest/p.name).exists(),"duplicate filename")
        shutil.copyfile(p,dest/p.name)
        index[n]=dict(file=p.name,sha256=sha(p))
    info=dict(profile=mode,run=os.getenv("GITHUB_RUN_ID","local"),attempt=os.getenv("GITHUB_RUN_ATTEMPT","1"),
              commit=os.getenv("GITHUB_SHA","local"),kernel=abi,arch=kernel["Architecture"],
              sysupgrade_sha256=sha(firmware),manifest_sha256=sha(manifest),installed=installed)
    put(dest/"catalog.json",dict(info=info,files=index))
    put(out/"companion.json",dict(info=info,catalog_sha256=sha(dest/"catalog.json")))
    print("POOL_OK",abi,len(files),info["sysupgrade_sha256"])
def select(folder):
    pool=Path(folder)
    need(not out.exists(),"use a clean output directory")
    obj=json.loads((pool/"catalog.json").read_text())
    info=obj["info"]
    for env,key in (("SOURCE_RUN","run"),("SOURCE_ATTEMPT","attempt"),("SOURCE_SHA","commit"),("IMAGE_SHA256","sysupgrade_sha256")):
        if os.getenv(env): need(os.environ[env]==info[key],"wrong "+key)
    md={}; paths={}; providers={}
    for n,item in obj["files"].items():
        p=pool/item["file"]
        need(p.name==item["file"] and p.parent==pool and p.suffix==".ipk" and not p.is_symlink() and sha(p)==item["sha256"],"digest "+n)
        m=meta(p)
        need(m["Package"]==n and m["Architecture"] in ("all","noarch",info["arch"]),"identity "+n)
        kernel_check(m,info["kernel"])
        paths[n]=p;md[n]=m
        for pr in m["Provides"].split(","):
            if pr.strip(): providers.setdefault(pr.split()[0],set()).add(n)
    need(md["kernel"]["Version"]==info["kernel"],"wrong kernel")
    want=set(selection("packages"))
    done=set();todo=list(want);present=set();review=[]
    while todo:
        n=todo.pop()
        if n in done:continue
        need(n in md,"missing "+n)
        done.add(n)
        if n in info["installed"]:
            need(info["installed"][n]==md[n]["Version"],"installed version mismatch "+n)
            present.add(n)
            if n not in want:continue
        for d in md[n]["Depends"].split(","):
            if not d.strip():continue
            options={s.strip().split()[0] for s in d.split("|")}
            if options=={"kernel"}:continue
            found=options & md.keys()
            if not found:found=set().union(*(providers.get(k,set()) for k in options))
            need(len(found)==1,"review "+n+" -> "+d)
            dep=next(iter(found))
            if "(" in d or "|" in d or dep not in options:review.append([n,d,dep,md[dep]["Version"]])
            todo.append(dep)
    out.mkdir()
    for n in sorted(done):
        if n in present and n not in want:continue
        target=out/("selected" if n in want else "dependencies")
        target.mkdir(exist_ok=True)
        shutil.copyfile(paths[n],target/paths[n].name)
    put(out/"packages.json",dict(source=info,requested=sorted(want),already_installed=sorted(present),
        review_version_or_provider=review,packages={n:md[n] for n in sorted(done)}))
    (out/"NOTICE.txt").write_text("Same-run catalog. Match sysupgrade SHA256 and running kernel ABI. Review version constraints and conflicts. Never force-install or bulk replace system packages.\n")
    (out/"SHA256SUMS").write_text("".join(sha(p)+"  "+str(p.relative_to(out))+"\n" for p in sorted(out.rglob("*")) if p.is_file()))
    print("POOL_SELECTION_OK",info["profile"],info["kernel"],sorted(want))
if __name__=="__main__":
    cmd,arg=sys.argv[1:]
    if cmd=="identity":identity(arg)
    elif cmd=="catalog":catalog(arg)
    elif cmd=="select":select(arg)
    elif cmd in ("apply","check","manifest"):profile(arg,cmd)
    else:raise SystemExit(cmd)
