"""Resolve exact IPK names from control metadata, requiring agent review of missing providers."""
import io,tarfile,subprocess as sp,shutil,re,json,email.parser
from pathlib import Path
from r139 import selection,need
def control(p):
    with p.open('rb') as f: ar=f.read(8)==b'!<arch>\n'
    if ar: data=sp.check_output(['ar','p',str(p),'control.tar.gz'])
    else:
        with tarfile.open(p) as t:
            f=next(x for x in t if x.name in ['control.tar.gz','./control.tar.gz'] and x.isfile())
            data=t.extractfile(f).read()
    with tarfile.open(fileobj=io.BytesIO(data)) as c:
        f=next(x for x in c if x.name in ['control','./control'] and x.isfile())
        return email.parser.Parser().parsestr(c.extractfile(f).read().decode())
def main():
    files={};meta={};providers={}
    for root in ['source/bin/packages','source/bin/targets/ipq50xx/arm/packages']:
        for p in Path(root).rglob('*.ipk'):
            need(not p.is_symlink() and p.resolve().is_relative_to(Path(root).resolve()),p)
            c=control(p);n=c['Package']
            need(n and n not in files and c['Architecture'] and c['Version'],'duplicate or incomplete: '+str(p))
            files[n]=p
            meta[n]={k:c.get(k,'') for k in ('Package','Version','Architecture','Depends','Provides','Conflicts')}
            for item in c.get('Provides','').split(','):
                if item.strip(): providers.setdefault(item.strip().split()[0],set()).add(n)
    want=selection('packages')
    todo=list(want);done=set(); external=set()
    while todo:
        n=todo.pop()
        if n in done: continue
        need(n in files,'missing '+n)
        done.add(n)
        for dep in meta[n]['Depends'].split(','):
            if not dep.strip(): continue
            choices=[a.strip().split()[0] for a in dep.split('|')]
            if choices==['kernel']:
                external.add(dep.strip());continue
            matches={a for a in choices if a in files}
            if not matches: matches=set().union(*(providers.get(a,set()) for a in choices))
            need(len(matches)==1,'review dependency '+n+' -> '+dep)
            todo.extend(matches)
    out=Path('r139-out');out.mkdir()
    for n in sorted(done):
        target=out/('selected' if n in want else 'dependencies')
        target.mkdir(exist_ok=True)
        dest=target/files[n].name
        need(not dest.exists(),dest)
        shutil.copyfile(files[n],dest)
    report={'requested':sorted(want),'kernel_constraints':sorted(external),
        'packages':{n:meta[n] for n in sorted(done)}}
    (out/'packages.json').write_text(json.dumps(report,indent=2))
    (out/'NOTICE.txt').write_text('Lab packages only. Verify architecture, dependency versions and kernel ABI. Do not bulk install dependencies or replace base components.\n')
    print('IPK_SELECTION_OK',len(want),'closure',len(done))
if __name__=='__main__':main()
