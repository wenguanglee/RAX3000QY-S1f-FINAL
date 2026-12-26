"""Cross-check S1f artifacts and the next-upgrade layout. No image code runs."""
import hashlib
import io
from pathlib import Path
import struct
import subprocess
import tarfile
import tempfile
from r152_metadata import inspect_image

PEB, LEB = 131072, 126976
PROFILES = {"base": (28,83,745), "plus": (28,87,741)}
OLD = "db7c9cdb6b6ffb4932fbcc56fd1b6c9f57e281d57f610148b292428daee15584"
PINS = {
    "lib/upgrade/platform.sh":"97e84db4827171ee6ef9a547368d356c320d5a004a27c1e448da8f448cbd04a9",
    "lib/upgrade/nand.sh":"9292c0ea7cb76186ad74fd9457bea5d57ab03b221df80e73d1afb9aab2262bbe",
    "sbin/sysupgrade":"4577878813345393ce6f4a3e221e97559973bf0c55da3f954032cfcec4f84c71",
}
PREFIX = "sysupgrade-cmcc_rax3000q/"

def require(ok, msg):
    if not ok:
        raise ValueError("R152: "+msg)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def projected(k, r, profile):
    require(profile in PROFILES, "unknown profile")
    require(0 < k <= 28*LEB and 0 < r <= 116*LEB,"tar size outside ceiling")
    a, b = ((n+LEB-1)//LEB for n in (k,r))
    result = (a,b,856-a-b)
    require(result==PROFILES[profile],
            "unexpected projected layout "+str(result)+" for "+profile+"; review allocation before changing pins")
    return result

def parse_tar(data):
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as t:
        all_members = t.getmembers()
        files = [m for m in all_members if m.isfile()]
        require(len(all_members)==4 and len(files)==3 and
                sum(m.isdir() and m.name.rstrip("/") == PREFIX[:-1] for m in all_members)==1 and
                {m.name for m in files}=={PREFIX+n for n in ("CONTROL","kernel","root")},"tar structure")
        def get(key, limit):
            m = t.getmember(PREFIX+key)
            require(m.isfile() and 0<m.size<=limit and not m.sparse, "bad member "+key)
            buf = t.extractfile(m).read()
            require(len(buf)==m.size,"short member")
            return buf
        require(get("CONTROL",4096).rstrip(b"\r\n")==b"BOARD=cmcc_rax3000q","CONTROL board")
        kernel, root = get("kernel",28*LEB), get("root",116*LEB)
    require(kernel[:4]==b"\xd0\x0d\xfe\xed" and root[:4]==b"hsqs" and len(root)>=96,"member magic")
    used = struct.unpack_from("<Q",root,40)[0]
    require(96 <= used <= len(root),"SquashFS bytes_used")
    return kernel,root,used

def factory_compare(blob, kernel, root, used, layout):
    # Also run the original check_factory for table names, types and flags.
    require(len(blob)==(2+sum(layout[:2]))*PEB,"Factory size")
    chunks = [{},{}]
    tables = {}
    for pos in range(0,len(blob),PEB):
        require(blob[pos:pos+4]==b"UBI#" and struct.unpack_from(">II",blob,pos+16)==(2048,4096),
                "Factory Erase Counter header")
        vid = pos+2048
        require(blob[vid:vid+4]==b"UBI!","Factory VID header")
        v,n=struct.unpack_from(">II",blob,vid+8)
        payload = blob[pos+4096:pos+PEB]
        if v==0x7fffefff:
            require(n in (0,1) and n not in tables,"layout copy index")
            t=payload[:3*172]
            require(tuple(struct.unpack_from(">I",t,j*172)[0] for j in range(3))==(*layout[:2],9),
                    "Factory volume reservations")
            for j,name in enumerate((b"kernel",b"rootfs",b"rootfs_data")):
                at=j*172
                require(t[at+12]==1 and t[at+144]==int(j==2) and
                        t[at+16:at+144].split(b"\0",1)[0]==name, "volume flags, type or name")
            tables[n]=t
        else:
            require(v in (0,1) and n not in chunks[v] and n<layout[v] and blob[vid+5]==1,
                    "invalid data volume")
            chunks[v][n]=payload
    require(set(tables)=={0,1} and tables[0]==tables[1],"Factory tables differ")
    for v,expected in enumerate((kernel,root[:used])):
        require(set(chunks[v])==set(range(layout[v])),"missing LEB")
        actual=b"".join(chunks[v][i] for i in range(layout[v]))
        require(actual[:len(expected)]==expected,"Factory and Sysupgrade payload mismatch")

def scripts(root, previous):
    pins=dict(PINS)
    if previous:
        pins["lib/upgrade/platform.sh"]=OLD
    with tempfile.TemporaryDirectory(prefix="r152-") as d:
        sq=Path(d)/"root.sq"
        sq.write_bytes(root)
        dest=Path(d)/"selected"
        subprocess.run(["unsquashfs","-no-progress","-no-xattrs","-d",str(dest),str(sq),*pins],
                       check=True,timeout=90,stdout=subprocess.DEVNULL,stdin=subprocess.DEVNULL)
        for name, pin in pins.items():
            path=dest/name
            require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(dest)
                    and 0<path.stat().st_size<262144 and digest(path.read_bytes())==pin,
                    "incorrect embedded script "+name)
    return pins

def verify_pair(factory,sysup,profile,previous=False):
    for p in (factory, sysup):
        require(p.is_file() and not p.is_symlink() and 0 < p.stat().st_size <= 20*1024*1024,
                "image type or size")
    data=sysup.read_bytes()
    meta=inspect_image(data)
    require(meta["compat_version"]=="1.0" and "cmcc,rax3000q" in meta["supported_devices"],
            "compatibility metadata")
    require(meta["signature_present"],"no outer signature record")
    k,r,used=parse_tar(data[:meta["payload_bytes"]])
    layout=projected(len(k),len(r),profile)
    f=factory.read_bytes()
    factory_compare(f,k,r,used,layout)
    pins=scripts(r,previous)
    return dict(profile=profile,platform_generation="R150" if previous else "R152",
                metadata=meta,sysupgrade_sha256=digest(data),factory_sha256=digest(f),
                kernel_bytes=len(k),root_bytes=len(r),root_used=used,
                kernel_margin=28*LEB-len(k),kernel_sha256=digest(k),root_used_sha256=digest(r[:used]),
                projected_layout=list(layout),script_sha256=pins,lab_only=True,
                factory_payload_match=True,signature_verified=False,deployment_approved=False)
