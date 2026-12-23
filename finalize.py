import os,sys,json,time,shutil,hashlib,subprocess as sp,signal,gzip,threading,traceback,fcntl,stat,tempfile
from pathlib import Path
import audit
B=audit.B; OLD=audit.S.parent; P=Path(__file__).resolve().parent
S=P/'work';G=1024**3;REV='r20123-e1ea5628d4-s1f-r99'
def need(ok,msg):
 if not ok:raise RuntimeError(str(msg))
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for buf in iter(lambda:f.read(1048576),b''):h.update(buf)
 return h.hexdigest()
def stats():
    v=shutil.disk_usage(S)
    m={a.split(':')[0]:int(a.split()[1]) for a in Path('/proc/meminfo').read_text().splitlines() if a.startswith(('MemAvailable:','SwapFree:'))}
    return (int(time.time()),v.free,os.statvfs(S).f_favail,m['MemAvailable'],m['SwapFree'])
def guard():
    _,f,i,a,_=stats()
    need(f>=19092631552,'insufficient start space')
    need(i>=1500000 and a>=6*1024*1024,'startup resources')
    need(not set(sp.check_output(['ps','-eo','comm='],text=True).split())&{'make','gmake','ninja','cc1','cc1plus','rustc','ld.lld'},'another build')
def supervise(args,out,env,log,metrics):
    proc=sp.Popen(args,stdout=sp.PIPE,stderr=sp.STDOUT,cwd=out,env=env,start_new_session=True,stdin=sp.DEVNULL)
    errs=[]
    def drain():
        try:
            with gzip.open(log,'xb',compresslevel=1) as z:
                while True:
                    b=proc.stdout.read1(65536)
                    if not b:break
                    z.write(b)
        except Exception as ex:errs.append(ex)
    t=threading.Thread(target=drain,daemon=True);t.start()
    low=0
    try:
        with metrics.open('x') as m:
            print('unix,free_B,free_inode,available_KiB,swapfree_KiB',file=m)
            while proc.poll() is None:
                row=stats();print(*row,sep=',',file=m,flush=True)
                low=low+1 if row[3]<1024*768 else 0
                need(row[1]>=2*G and row[2]>=300000 and row[3]>=256*1024 and low<3 and not errs,'resource/log stop')
                try:proc.wait(timeout=5)
                except sp.TimeoutExpired:pass
        t.join(30);need(not t.is_alive() and not errs,'log failed')
        return proc.returncode
    except BaseException:
        try:os.killpg(proc.pid,signal.SIGTERM)
        except ProcessLookupError:pass
        for _ in range(15):
            proc.poll()
            try:os.killpg(proc.pid,0)
            except ProcessLookupError:break
            time.sleep(1)
        else:
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
        proc.wait();t.join(10);raise
def paths():
 return (P/'dirs.txt').read_text().splitlines()
def verifyinputs(s):
 dl=json.loads((P/'dl.json').read_text())
 need(len(dl)==130,'dl inventory')
 for name,h in dl.items():
  q=s/'dl'/name
  need(Path(name).name==name and q.resolve()==q and digest(q)==h,name)
 need(digest(s/'.config')=='5ed879ddfed90c7991ad6bf433b78ac007dd720e32e68c95a477b97afa9963a6','config')
 for n,h in {'files/sbin/sysupgrade':'4577878813345393ce6f4a3e221e97559973bf0c55da3f954032cfcec4f84c71','files/lib/upgrade/platform.sh':'db7c9cdb6b6ffb4932fbcc56fd1b6c9f57e281d57f610148b292428daee15584','files/lib/upgrade/nand.sh':'9292c0ea7cb76186ad74fd9457bea5d57ab03b221df80e73d1afb9aab2262bbe','package/network/utils/iwinfo/patches/901-s1f-scan.patch':'5ed186ff7740655597ccbbbedc1e8e111ca4565c1565a416a274c8cb94aa91b7'}.items():need(digest(s/n)==h,n)
 js=(s/'feeds/luci/modules/luci-mod-network/htdocs/luci-static/resources/view/network/wireless.js').read_text()
 need('getScanListFull' in js and 'scanGeneration' in js,'scan')
 need(len(set(paths()))==54 and all(stat.S_IMODE((s/'files'/n).lstat().st_mode)==0o755 for n in paths()),'overlay')
def snapshot():
 need(P==B/'RAX3000QY-FINAL' and not (P/'source').exists(),'fresh final directory')
 for name,h in [('R8_132_R126_WEB/R126-perm0755-sysupgrade.bin','ee70eb49dbf5a7bb6f6d46b266f284748d9143c38485bad616d1d40131ba9087'),('R8_117_S1f_REVIEW/S1f-recovery-factory.ubi','37367afd8c84fa2e53b3f71a1a2c09d2e615632ec3fe59895f168af1abae5de2')]:
  need(digest(B/name)==h,name)
 old=OLD/'source';dst=P/'source'
 need(old.resolve()==old and shutil.disk_usage(P).free>2*G,'source/space')
 shutil.copyfile(OLD/'docs/r98/dl.json',P/'dl.json')
 skip={'bin','build_dir','staging_dir','tmp','logs','log','dl','.ccache','tmpfs','build.log','version','.config.old'}
 def ignore(p,ns):
  return {n for n in ns if (Path(p)==old and n in skip) or n in ('.git','.ssh','.gnupg','__pycache__','authorized_keys','sysupgrade.tgz') or n.startswith(('key-build','secret-key','id_rsa','id_ed25519','dropbear_rsa_host_key','dropbear_ed25519_host_key'))}
 shutil.copytree(old,dst,symlinks=True,ignore=ignore)
 for p in dst.rglob('*'):
  if p.is_symlink():
   v=os.readlink(p)
   if os.path.isabs(v) and Path(v).is_relative_to(old):
    p.unlink();p.symlink_to(os.path.relpath(dst/Path(v).relative_to(old),p.parent))
   if not p.is_relative_to(dst/'files'):need(p.resolve().is_relative_to(dst) and p.exists(),p)
 for n in paths():
  p=dst/'files'/n
  need(not Path(n).is_absolute() and '..' not in Path(n).parts and p.resolve()==p,n)
  p.mkdir(exist_ok=True,parents=True);p.chmod(0o755)
 (dst/'version').write_text(REV+'\n')
 (dst/'dl').mkdir()
 for n in json.loads((P/'dl.json').read_text()):
  q=old/'dl'/n;need(Path(n).name==n and q.resolve()==q,n)
  shutil.copy2(q,dst/'dl'/n)
 verifyinputs(dst)
 (P/'host.txt').write_text(sp.check_output(['dpkg-query','-W'],text=True))
 arc=P/'source-offline.tar'
 sp.run(['tar','-cf',arc,'source','dirs.txt','dl.json','audit.py','finalize.py','README.md','host.txt'],cwd=P,check=True)
 sp.run(['tar','-df',arc],cwd=P,check=True)
 (P/'SOURCE.sha256').write_text(digest(arc)+'  '+arc.name+'\n')
 print('SOURCE_SNAPSHOT_OK',arc,arc.stat().st_size)
def build():
 need(not S.exists() and not (P/'verification').exists(),'fresh build')
 arc=P/'source-offline.tar'
 sp.run(['sha256sum','-c','SOURCE.sha256'],cwd=P,check=True)
 sp.run(['tar','-df',arc],cwd=P,check=True)
 verifyinputs(P/'source')
 need(shutil.disk_usage(P).free>=20*G,'SPACE_HOLD')
 shutil.copytree(P/'source',S,symlinks=True)
 verifyinputs(S);guard()
 need(not list(S.glob('key-build*')),'no inherited keys')
 env=dict(PATH='/usr/local/bin:/usr/bin:/bin',HOME=str(S),USER=os.environ['USER'],LANG='C',LC_ALL='C',TZ='UTC',TERM='dumb',REVISION=REV)
 args=['bwrap','--unshare-net','--die-with-parent','--ro-bind','/','/','--bind',str(S),str(S),'--dev','/dev','--proc','/proc','--tmpfs','/tmp','--tmpfs','/run','--chdir',str(S),'make','-j6','V=s','REVISION='+REV]
 os.umask(0o022)
 try:rc=supervise(args,S,env,P/'compile.log.gz',P/'metrics.csv')
 finally:os.umask(0o077)
 print('BUILD_RC',rc);need(rc==0,'build failed')
 verifyinputs(S)
 out=S/'bin/targets/ipq50xx/arm'
 img=out/audit.N
 import tarfile
 with tarfile.open(img,'r:') as t:
  sq=P/'verify.sq';sq.write_bytes(t.extractfile('sysupgrade-cmcc_rax3000q/root').read())
  k=t.extractfile('sysupgrade-cmcc_rax3000q/kernel').read()
 rows=audit.manifest(str(P/'actual'),sq)
 need(all(rows[n][:2]==['drwxr-xr-x','0/0'] for n in paths()),'directory drift')
 for n in ('sbin/sysupgrade','lib/upgrade/nand.sh','lib/upgrade/platform.sh'):
  need(rows[n][3]==digest(S/'files'/n),n)
 for m in ('ath11k','ecm','qca-nss-drv','qca-nss-dp','qca-ssdk'):need('lib/modules/5.4.164/'+m+'.ko' in rows,m)
 for n in ('usr/lib/libiwinfo.so.20210430','www/luci-static/resources/view/network/wireless.js'):
  need(n in rows,n)
 need(b'getScanListFull' in audit.fetch('-cat',sq,'www/luci-static/resources/view/network/wireless.js'),'scan UI')
 print('FIT',len(k),audit.sha(k),'ROOT',sq.stat().st_size,digest(sq),'LAB_IMAGE',digest(img))
 proof=P/'verification';proof.mkdir()
 for p in out.iterdir():
  if p.is_file() and p.suffix in ['.manifest','.buildinfo']:shutil.copyfile(p,proof/p.name)
 (proof/'LAB_ONLY.txt').write_text('No flash. Clean build only. '+'SHA256 '+digest(img)+'\n')
 sp.run(['tar','-df',arc],cwd=P,check=True)
 print('CLEAN_BUILD_54_PASS_NO_FLASH')
 sq.unlink()
 need(S.resolve()==S and S.parent==P and S.name=='work' and not os.path.ismount(S),'scope')
 shutil.rmtree(S)
 print('NEW_WORK_CLEANED')
if __name__=='__main__':
 os.umask(0o077)
 need(os.getuid()!=0 and P.stat().st_uid==os.getuid() and stat.S_IMODE(P.stat().st_mode)==0o700,'private project')
 fd=os.open(P,os.O_RDONLY);fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 {'snapshot':snapshot,'build':build}[sys.argv[1]]()
