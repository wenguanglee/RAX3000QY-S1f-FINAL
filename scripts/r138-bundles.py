"""Fetch verified offline dependency archives. Never unpack arbitrary paths or overwrite files."""
import hashlib, json, os, re, shutil, subprocess, tarfile, tempfile
from pathlib import Path, PurePosixPath
ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/wenguanglee/RAX3000QY-S1f-FINAL/releases/download/dl-qsdk-10/"
BUNDLES = [
 ("qsdk-dl-bundle.tar.gz",10,333469675,"3e7419c16fc59094b26a3723ba04a3ae15ad0fef488833ffcbc307927e65c658"),
 ("dl-extra-23.tar.gz",23,57850964,"3ba3e26535bc09ca54f3d2ac9db5cb7a92eba7e291d65e97daea07d27a965fa5"),
]
MAX_ARCHIVE = 1_500_000_000
def require(x,msg):
    if not x: raise SystemExit(msg)
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda:f.read(1048576),b""): h.update(block)
    return h.hexdigest()
def extract_verified(tf, pins, present, seen, dl, td):
    """Only allow regular files named <name> or dl/<name>, verifying every member hash."""
    before = len(seen)
    for entry in tf:
        path = PurePosixPath(entry.name)
        require(not path.is_absolute() and ".." not in path.parts and len(path.parts) <= 2,
                "unsafe path")
        require(path.parts[0] != "dl" or len(path.parts) == 2, "unsafe path")
        if entry.isdir(): continue
        n = path.name
        require(entry.isfile() and n in pins and n not in seen, "invalid member: " + n)
        seen.add(n)
        tmp = Path(td) / ("item-" + str(len(seen)))
        with tf.extractfile(entry) as inp, tmp.open("xb") as out:
            shutil.copyfileobj(inp, out)
        require(sha(tmp) == pins[n], "member hash: " + n)
        if n not in present:
            os.link(tmp, dl / n)
        tmp.unlink()
    return len(seen) - before
def main():
    dl=ROOT/"source/dl"
    require(dl.resolve()==dl,"unexpected dl path")
    dl.mkdir(exist_ok=True)
    pins=json.loads((ROOT/"dl.json").read_text())
    require(isinstance(pins,dict) and len(pins)==130,"check dl.json format")
    present=set()
    for name,h in pins.items():
        require(Path(name).name==name and name not in ("",".","..") and re.fullmatch("[0-9a-f]{64}",h),"bad pin")
        f=dl/name
        if os.path.lexists(f):
            require(not f.is_symlink() and f.is_file() and sha(f)==h,"mismatch: "+name)
            present.add(name)
    missing = set(pins) - present
    if not missing:
        print("DL_CACHE_OK 130")
        return
    custom = os.environ.get("DL_BUNDLE_URL","").strip()
    if custom:
        require(custom.startswith("https://") and "@" not in custom.split("/",3)[2],
                "DL_BUNDLE_URL must be an https URL without embedded credentials")
        token = os.environ.get("DL_BUNDLE_TOKEN","").strip()
        print("Using configured DL_BUNDLE_URL")
        with tempfile.TemporaryDirectory(dir=dl) as td:
            p = Path(td) / "custom-bundle.tar.gz"
            cmd = ["curl","-q","-fsSL","--proto","=https","--proto-redir","=https",
                   "--retry","3","--connect-timeout","30","--max-time","1800","-o",str(p)]
            if token:
                cmd += ["-H","Authorization: Bearer " + token]
            cmd.append(custom)
            subprocess.run(cmd,check=True)
            require(p.is_file() and 0 < p.stat().st_size <= MAX_ARCHIVE,"custom archive size")
            seen=set()
            with tarfile.open(p,"r:gz") as tf:
                count = extract_verified(tf,pins,present,seen,dl,td)
            require(missing <= seen,"custom archive missing pinned members: " + ",".join(sorted(missing-seen)))
            print("CUSTOM_BUNDLE_OK",count,"DL_TOTAL_OK",len(present | seen))
        return
    seen=set()
    with tempfile.TemporaryDirectory(dir=dl) as td:
        for archive,count,size,h in BUNDLES:
            p=Path(td)/archive
            if os.environ.get("R138_BUNDLE_DIR"):
                p=Path(os.environ["R138_BUNDLE_DIR"])/archive
            else:
                subprocess.run(["curl","-q","-fsSL","--proto","=https","--proto-redir","=https","--retry","3","--connect-timeout","30","--max-time","1200","-o",str(p),URL+archive],check=True)
            require(p.is_file() and p.stat().st_size==size and sha(p)==h,"archive mismatch: "+archive)
            with tarfile.open(p,"r:gz") as tf:
                got = extract_verified(tf,pins,present,seen,dl,td)
            require(got==count,"wrong member count: "+archive)
            print("BUNDLE_OK",archive,count)
if __name__=="__main__": main()
