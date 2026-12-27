import re
from pathlib import Path
import sys,hashlib,difflib,subprocess,tempfile,tarfile
def read(p,h):
 b=Path(p).read_bytes()
 if hashlib.sha256(b).hexdigest()!=h:raise ValueError(p)
 return b
b=read(sys.argv[1],'db7c9cdb6b6ffb4932fbcc56fd1b6c9f57e281d57f610148b292428daee15584')
live=read(sys.argv[2],'896578e2bf62c9e2a6c723c66f20082d175a2bdaf1505f82f92e98ec47d8c8b6').decode().split('BEGIN_07\n')[1].split('END_07')[0].splitlines()
if len(sys.argv)!=5 or not re.fullmatch('[0-9a-f]{64}',sys.argv[4]):sys.exit('pass platform live image archived_sha256')
read(sys.argv[3],sys.argv[4])
with tarfile.open(sys.argv[3]) as t:k,r=[t.getmember('sysupgrade-cmcc_rax3000q/'+n).size for n in ('kernel','root')]
orig=b.decode()
old=orig.splitlines()[232]
if 'r_res" = 116' not in old or orig.count(old)!=1:raise ValueError('source')
L=126976
q=(r+L-1)//L
if (k+L-1)//L!=28 or not 81<=q<=116:sys.exit('OUTSIDE_REVIEWED_MODEL')
pairs=sorted({(116,712),(87,741),(q,828-q)})
allowed='|'.join(f'28:{a}:{d}' for a,d in pairs)
new="""	# CMCC RAX3000Q: reference, measured and build-derived volume pairs.
	[ "$avail" = 0 ] || return 1
	case "$k_res:$r_res:$d_res" in
		%s) ;;
		*) return 1 ;;
	esac
	[ "$kernel_lebs" = 28 ] || return 1
	[ "$root_lebs" -ge 81 ] && [ "$root_lebs" -le 116 ] || return 1""" % allowed
print("MODEL",allowed,"TARGET",k,r,q,"DATA",828-q)
cand=orig.replace(old,new)
Path('layout.diff').write_text(''.join(difflib.unified_diff(orig.splitlines(True),cand.splitlines(True),'original/platform.sh','candidate/platform.sh')))
def pure(s):
 parts=[]
 for n in ('sysfs','sysfs_num','layout_check'):
  i=s.index('cmcc_rax3000q_'+n+'() {');parts.append(s[i:s.index('\n}',i)+2])
 return '\n'.join(parts)
data={a[5:]:v for a,v in (x.split('=',1) for x in live if x.startswith('/sys/'))}
if len(data)!=33 or not all(x in live for x in ('rootfs_matches=1','root_token_grep_rc=0','nested_count=3')):raise ValueError('fixture')
data['mtd']=next(x for x in live if x.startswith('mtd15:'))
data['cmdline']='root=/dev/ubiblock0_1'
u='class/ubi/ubi0/'
def vol(a,d):return {'ubi0_1/reserved_ebs':a,'ubi0_2/reserved_ebs':d}
L=126976
cases=[('live',{},k,r,1,0),('reference',vol(116,712),k,r,0,0),('limit',{},k,116*L,1,0),('over',{},k,116*L+1,1,1),('shortkern',{},27*L,r,1,1),('shortroot',{},k,80*L,1,1),('wrongsum',vol(87,740),k,r,1,1),('lowdata',vol(117,711),k,r,1,1)]
for name,val in [('mtd_num',14),('ro_mode',1),('bad_peb_count',1),('reserved_for_bad',19),('avail_eraseblocks',1),('total_eraseblocks',879),('volumes_count',2),('ubi0_0/reserved_ebs',29),('ubi0_1/type','static'),('ubi0_1/usable_eb_size',None),('ubi0_2/corrupted',1),('ubi0_1/upd_marker',1),('ubi0_0/name','other'),('ubi0_3/name','extra')]:cases.append((name,{name:val},k,r,1,1))
for i in range(80,118):
 cases.append(('pair'+str(i),vol(i,828-i),k,r,int(i!=116),int((i,828-i) not in pairs)))
cases.extend([('kernel_over',{},28*L+1,r,1,1),('wrong_name',{'ubi0_1/name':'kernel'},k,r,1,1)])
fail=0
for name,delta,K,R,*want in cases:
 with tempfile.TemporaryDirectory() as tmp:
  for key,v in {**data,**{u+x:y for x,y in delta.items()}}.items():
   if v is None:continue
   p=Path(tmp)/key;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(str(v)+'\n')
  for j,s in enumerate([orig,cand]):
   z=subprocess.run(['/bin/sh','-x','-s'],cwd=tmp,env=dict(PATH='/usr/bin:/bin',LC_ALL='C',CMCC_SYS_ROOT=tmp,CMCC_PROC_ROOT=tmp),input=pure(s)+'\ncmcc_rax3000q_layout_check %d %d\n'%(K,R),text=True,capture_output=True,timeout=5)
   print(name,['original','candidate'][j],want[j],z.returncode,z.stderr.replace(tmp,'TMP').splitlines()[-2:])
   fail+=z.returncode!=want[j]
print('TOTAL',2*len(cases),'FAIL',fail)
if fail:sys.exit(1)
subprocess.run(['/bin/sh','-n'],input=cand,text=True,check=True)
Path('candidate.sh').write_text(cand)
print('CANDIDATE_SHA',hashlib.sha256(cand.encode()).hexdigest())
