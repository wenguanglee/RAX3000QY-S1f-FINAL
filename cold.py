from finalize import *
def idle():
 need(not set(sp.check_output(['ps','-eo','comm='],text=True).split())&{'make','gmake','ninja','cc1','cc1plus','rustc','ld.lld','fakeroot','mksquashfs4'},'active build')
def archive():
 os.umask(0o077)
 need(P==B/'RAX3000QY-FINAL' and os.getuid()!=0 and P.stat().st_uid==os.getuid() and stat.S_IMODE(P.stat().st_mode)==0o700,'scope')
 sp.run(['sha256sum','-c','SOURCE.sha256'],cwd=P,check=True)
 sp.run(['tar','-df',P/'source-offline.tar'],cwd=P,check=True)
 verifyinputs(P/'source')
 idle()
 t=OLD/'source/build_dir';vault=OLD/'docs/r133-cold'
 need(t.resolve()==t and t.is_dir() and not os.path.ismount(t) and t.stat().st_uid==os.getuid() and vault.resolve()==vault,'path')
 need(not any(Path(line.split()[4]).is_relative_to(t) for line in Path('/proc/self/mountinfo').read_text().splitlines()),'mount')
 need(shutil.disk_usage(P).free>4*G,'cold space')
 vault.mkdir(mode=0o700)
 out=vault/'build_dir.tar.gz'
 print('COLD_BEFORE',shutil.disk_usage(P).free,flush=True)
 with out.open('xb') as h:
  proc=sp.Popen(['tar','--format=posix','--one-file-system','-czf','-', 'build_dir'],cwd=t.parent,stdout=h)
  try:
   while proc.poll() is None:
    need(shutil.disk_usage(vault).free>2*G,'archive space')
    time.sleep(2)
   need(proc.returncode==0,'archive failed')
  finally:
   if proc.poll() is None:proc.terminate();proc.wait()
  h.flush();os.fsync(h.fileno())
 sp.run(['gzip','-t',out],check=True)
 (vault/'SHA256SUMS').write_text(digest(out)+'  '+out.name+'\n')
 sp.run(['sha256sum','-c','SHA256SUMS'],cwd=vault,check=True)
 sp.run(['tar','-dzf',out],cwd=t.parent,check=True)
 idle()
 need(t.resolve()==t and shutil.rmtree.avoids_symlink_attacks,'scope')
 shutil.rmtree(t)
 print('COLD_VERIFIED',out,shutil.disk_usage(P).free)
if __name__=='__main__':archive()
