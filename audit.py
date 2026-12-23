from collections import Counter
from pathlib import Path
import os,sys,hashlib,tarfile,io,tempfile,subprocess as sp,json,shutil,re,lzma,gzip,struct
B=Path('/DATA/Downloads/RAX3000QY')
S=B/'RAX3000QY-S1f/source'
N='immortalwrt-ipq50xx-arm-cmcc_rax3000q-squashfs-nand-sysupgrade.bin'
src={'S1f':B/'S1f_Web_R8_89/S1f-sysupgrade.bin','R100':S/'bin/targets/ipq50xx/arm'/N}
pin={'S1f':'c61d42640d01cbe9b00962fc79bf6660d4fde47c0ec59d2af552bf455ffec30a','R100':'75ff888a2ac45293692e9a5316c3f81dbac167e88721e37765181abce19904d2'}
import zlib,stat
src['R100']=S.parent/'docs/r110/R100_snapshot'/src['R100'].relative_to(S.parent)
src['R111']=S.parent/'docs/r111/S1f-R111-candidate-sysupgrade.bin'
pin['R111']='d89350d44ec4b7166a8c90b746695a563fa75263e5af58c5df097f2108e7dcd3'
def need(c,m):
    if not c:raise RuntimeError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def tool(n):
    p=S/'staging_dir/host/bin'/n
    return str(p) if p.is_file() else shutil.which(n) or n
def field(p,node,prop):
    b=sp.check_output([tool('fdtget'),'-t','bx',p,node,prop],timeout=120)
    return bytes(int(x,16) for x in b.split())
def check(p,node):
    b=field(p,node,'data')
    for sub,alg,v in [('hash@1','crc32',struct.pack('>I',zlib.crc32(b))),('hash@2','sha1',hashlib.sha1(b).digest())]:
        child=node+'/'+sub
        need(field(p,child,'algo').rstrip(b'\0')==alg.encode() and field(p,child,'value')==v,node+' '+alg)
    print(node,'HASH_OK',len(b),sha(b))
    return b
def inspect(tag,p,d):
    d.mkdir()
    need(p.resolve()==p and sha(p.read_bytes())==pin[tag],tag+' hash/path mismatch')
    print(tag,'INPUT_OK')
    with tarfile.open(p,'r:') as t:
        for part in ['kernel','root']:
            m=t.getmember('sysupgrade-cmcc_rax3000q/'+part)
            need(m.isfile() and m.size<32*1024**2,part)
            (d/part).write_bytes(t.extractfile(m).read())
    k=check(d/'kernel','/images/kernel@1')
    dt=check(d/'kernel','/images/fdt@1')
    a=lzma.LZMADecompressor()
    raw=a.decompress(k,max_length=32*1024**2)
    need(len(raw)<32*1024**2 and a.eof,'LZMA incomplete')
    print(tag,'RAW',len(raw),sha(raw),'trailing',len(a.unused_data))
    print('R105_REF_MATCH',sha(raw)==('89d6aac938d56bf49ca57ea12104210cc0b15576c4f480f2399f9ef23dec7df6' if tag=='S1f' else '12df103d740772f2c5a42768517024cf3a7e12332efe758e2e13e53b5ca59bba'))
    return raw,dt
pairs=[('R100','R111'),('S1f','R111'),('S1f','R100')]
def listing(data):
    rows={}
    for line in data.decode('utf-8','surrogateescape').splitlines():
        if not line.strip():continue
        m=re.fullmatch(r'([dlcbps-]\S{9})\s+(\d+/\d+)\s+([0-9]+(?:\s*,\s*[0-9]+)?)\s+\d{4}-\d\d-\d\d\s+\d\d:\d\d(?::\d\d)?\s+squashfs-root(?:/(.*))?',line)
        if not m:
            if line.startswith(('Parallel unsquashfs:', 'Creating ')) or re.match(r'^\d+ (inodes|files|blocks)',line):continue
            raise ValueError('unexpected listing '+repr(line[:100]))
        mode,owner,size,path=m.groups()
        path=path or '.'
        val=None
        if mode[0]=='l':
            path,sep,target=path.partition(' -> ')
            need(sep and target,'symlink format')
            val=sha(os.fsencode(target))
        need(path not in rows and not path.startswith('/') and '..' not in path.split('/'),'path')
        if mode[0] in 'bc':val=size.replace(' ','')
        rows[path]=[mode,owner,int(size) if mode[0]=='-' else None,val]
    need('dev/console' in rows and rows['dev/console'][0][0]=='c' and 'sbin/procd' in rows,'incomplete list')
    return rows
def fetch(*args):
    r=sp.run([tool('unsquashfs'),*args],capture_output=True,timeout=90,env=dict(os.environ,LC_ALL='C'))
    need(r.returncode==0,'unsquashfs rc='+str(r.returncode)+' '+repr(r.stderr[:240]))
    return r.stdout
def manifest(tag,f):
    rows=listing(fetch('-lln',f))
    print(tag,'LIST',Counter(v[0][0] for v in rows.values()),'CONSOLE',rows['dev/console'])
    count=0
    for path,v in rows.items():
        if v[0][0]!='-':continue
        data=fetch('-processors','1','-cat',f,path)
        need(len(data)==v[2],'size mismatch '+repr(path))
        v[3]=sha(data)
        count+=1
        if count%500==0:print(tag,'FILES_READ',count)
    Path(tag+'.manifest.json').write_text(json.dumps(rows,sort_keys=True))
    print(tag,'MANIFEST_OK',count)
    return rows
