"""Build SQLite V9.5. Reuse signed V9.4 app, back up edited files."""
from catalog import HERE,HOT,BASE,PLANS,PRIORITY,recipe,names,export
from fixture import sha,inspect_db,CONFIRM,create
import argparse,csv,hashlib,json,os,subprocess,shutil,uuid,time,re,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
SRC=HERE/'src'
CONF=json.loads((HERE/'source.json').read_text())
def run(*args,cwd=None):
    p=subprocess.run(list(map(str,args)),capture_output=True,text=True,encoding='utf-8',errors='replace',cwd=cwd,timeout=300)
    if p.returncode:raise RuntimeError((p.stdout+p.stderr)[:1600]+'\n'+subprocess.list2cmdline(list(map(str,args)))[:900])
    return p.stdout
def save(p,x):
    p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def table(p,rr):
    with p.open('w',encoding='utf-8-sig',newline='') as h:
        w=csv.DictWriter(h,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project',type=Path,default=Path(r'D:\AI-Compiler\SQLiteBench94'))
    ap.add_argument('--ndk',type=Path,default=Path(r'D:\DevEco Studio\sdk\default\openharmony\native'))
    ap.add_argument('--jobs',type=int,default=4)
    ap.add_argument('--host-bin',type=Path)
    ap.add_argument('--probe-only',action='store_true')
    ap.add_argument('--build-only',action='store_true')
    ap.add_argument('--csv',type=Path,help='optional independent data window')
    ap.add_argument('--skip',type=int,default=0)
    a=ap.parse_args()
    if not 1<=a.jobs<=32 or a.skip<0 or (a.skip and not a.csv):ap.error('Check --jobs or --skip with --csv')
    host=a.host_bin is not None
    project=a.project.resolve()
    install=not (a.probe_only or host or a.build_only)
    bundle='host'
    if install:
        app=(project/'AppScope/app.json5').read_text(encoding='utf-8-sig')
        if not re.search(r'["\x27]?bundleName["\x27]?\s*:\s*["\x27]com\.example\.sqlitebench94["\x27]',app):
            raise RuntimeError('Use your signed V9.4 SQLiteBench94 project')
        bundle='com.example.sqlitebench94'
        page=project/'entry/src/main/ets/pages/Index.ets'
        if not any(x in page.read_text(encoding='utf-8') for x in ['Sql94Config','Sql95Config']):
            raise ValueError('Expected installed V9.4 or V9.5 page')
    ndk=a.ndk.resolve();bin=a.host_bin.resolve() if host else ndk/'llvm/bin'
    suffix='-15' if host else ('.exe' if os.name=='nt' else '')
    cc,opt,elf=[bin/(x+suffix) for x in ('clang','opt','llvm-readelf')]
    target=[] if host else ['--target=aarch64-linux-ohos','--sysroot='+str(ndk/'sysroot')]
    versions={v.name:run(v,'--version').split('InstalledDir:')[0] for v in [cc,opt,elf]}
    print(versions[cc.name].splitlines()[0],flush=True)
    tag=uuid.uuid4().hex[:12]
    out=HERE/('host_builds' if host else 'builds')/(time.strftime('%Y%m%d_%H%M%S_')+tag)
    obj=out/'obj';libs=out/'libs'
    for d in [obj,libs]:d.mkdir(parents=True)
    export()
    srcs=CONF['units']
    if len(set(srcs))!=101 or not set(HOT)<=set(srcs):raise ValueError('Invalid sources')
    flags=[*target,*CONF['flags'],'-I',SRC]
    probe=obj/'probe.c';probe.write_text('int f(int x){return x+1;}\n')
    run(cc,*flags,*CONF['frontend'],probe,'-o',obj/'probe.bc')
    pipes=sorted({recipe(k,u) for k in PLANS for u in HOT if recipe(k,u) not in ['O2','O3','Os']})
    bad={}
    for pipe in pipes:
        try:run(opt,'-verify-each','-passes='+pipe,obj/'probe.bc','-disable-output',cwd=obj)
        except (RuntimeError,subprocess.TimeoutExpired) as e:bad[pipe]=str(e)
    save(out/'probe.json',dict(accepted=[p for p in pipes if p not in bad],unsupported=bad))
    print('Pass probe',len(pipes)-len(bad),'/',len(pipes),'pipelines. Unsupported:',len(bad))
    for k,p in PLANS.items():
        if any(recipe(k,u) in bad for u in HOT):print('UNSUPPORTED',k,p['title'])
    if any('default<'+x+'>' in bad for x in ['O2','O3']):raise RuntimeError('IR controls unsupported')
    if a.probe_only:return
    db=HERE/'confirm.db'
    if a.csv:
        db=out/'events.db';create(db,a.csv,a.skip,262144)
    elif sha(db)!=CONFIRM['db_sha256']:raise ValueError('Wrong bundled DB')
    data=inspect_db(db,out,a.csv.name if a.csv else '2019-Oct.csv',a.skip if a.csv else 720896,262144)
    print('V9.4 DB match:',data['same_db_as_kaggle'],flush=True)
    run(cc,*flags,'-O2','-I',out,'-c',HERE/'bench.c','-o',obj/'bench.o')
    for level in ['O2','O3']:
        for u in HOT:
            run(cc,*flags,'-'+level,'-Xclang','-disable-llvm-passes','-emit-llvm','-c',SRC/(u+'.c'),'-o',obj/(u+level+'.bc'))
    tasks=sorted(set((u,recipe(k,u)) for k in PLANS for u in srcs))
    def compile_one(job):
        u,p=job
        if p in bad:return None,bad[p]
        dest=obj/(u+'_'+hashlib.sha256(p.encode()).hexdigest()[:12]+'.o')
        try:
            if p in ['O2','O3','Os']:
                run(cc,*flags,'-'+p,'-c',SRC/(u+'.c'),'-o',dest)
            else:
                level='O2' if p=='default<O2>' else 'O3'
                bc=dest.with_suffix('.bc')
                run(opt,'-verify-each','-passes='+p,obj/(u+level+'.bc'),'-o',bc,cwd=obj)
                run(cc,*target,'-fPIC','-'+level,'-Xclang','-disable-llvm-passes','-c',bc,'-o',dest)
            return dest,sha(dest)
        except (RuntimeError,subprocess.TimeoutExpired) as e:return None,str(e)
    objects={};hashes={};errors=[]
    with ThreadPoolExecutor(a.jobs) as pool:
        for i,(key,(fp,v)) in enumerate(zip(tasks,pool.map(compile_one,tasks)),1):
            if fp is None:
                errors.append(dict(unit=key[0],pipeline=key[1],reason=v))
                print('SKIP object',key[0],key[1],v[:120],flush=True)
            else:objects[key]=fp;hashes[key]=v
            if i%20==0 or i==len(tasks):print('Compiled',i,'/',len(tasks),flush=True)
    save(out/'errors.json',errors)
    seen={};librows=[];allhash={};active=[];skipped={}
    for k,info in PLANS.items():
        keys=[(u,recipe(k,u)) for u in srcs]
        absent=[u for u,p in keys if (u,p) not in objects]
        if absent:
            skipped[k]='failed units: '+','.join(absent)
            if k in BASE:raise RuntimeError(k+' failed. See '+str(out/'errors.json'))
            continue
        group=tuple(hashes[key] for key in keys)
        allhash[k]=dict(zip(srcs,group))
        dup=seen.get(group,'')
        if dup and k not in BASE:
            skipped[k]='same objects as '+dup
            print('DUPLICATE',k,dup);continue
        lib=libs/('libsql95_'+k.lower()+'.so')
        run(cc,*target,'-O2','-fPIC','-DBUILD_ID="'+tag+'_'+k+'"','-c',HERE/'identity.c','-o',obj/'id.o')
        try:
            run(cc,*target,'-shared','-Wl,-z,defs','-Wl,-z,now','-Wl,-s','-Wl,-soname,'+lib.name,
                '-Xlinker','--version-script='+str(HERE/'exports.txt'),'bench.o','id.o',
                *[objects[key].name for key in keys],'-lm','-ldl','-pthread','-o',lib,cwd=obj)
            if not host and 'AArch64' not in run(elf,'-h',lib):raise RuntimeError('Expected ARM64')
            dyn=run(elf,'--dyn-syms','--wide',lib)
            if 'sqlite94_run' not in dyn or 'sqlite94_id' not in dyn or 'sqlite3_open_v2' in dyn:raise RuntimeError('Check exports')
            m=re.search(r'\]\s+\.text\s+\S+\s+[0-9a-fA-F]+\s+[0-9a-fA-F]+\s+([0-9a-fA-F]+)',run(elf,'-SW',lib))
            if not m:raise RuntimeError('No text section')
        except (RuntimeError,subprocess.TimeoutExpired) as e:
            if k in BASE:raise
            skipped[k]=str(e)[:350];lib.unlink(missing_ok=True);continue
        seen[group]=k;active.append(k)
        ref=info['base']
        diff=[u for u in srcs if allhash[k][u]!=allhash[ref][u]]
        librows.append(dict(plan=k,title=info['title'],group=info['group'],base=ref,changed_vs_base=' '.join(diff),
          library=lib.name,bytes=lib.stat().st_size,text_bytes=int(m[1],16),sha256=sha(lib),duplicate_control=dup))
        print('Built',k,info['title'],flush=True)
    table(out/'libraries.csv',librows);save(out/'objects.json',allhash)
    shutil.copyfile(HERE/'Pass_Catalog.csv',out/'Pass_Catalog.csv')
    save(out/'manifest.json',dict(tag=tag,bundle=bundle,target=target[:1],versions=versions,sqlite='3.50.4',flags=CONF['flags'],
        source=srcs,hot=HOT,plans=PLANS,active=active,skipped=skipped,priority=PRIORITY,data=data,
        sqlite_sources={v.name:sha(v) for v in SRC.iterdir() if v.is_file()},driver_sha256=sha(HERE/'bench.c')))
    print('Active',len(active),'Skipped',skipped)
    if len(active)<=4:raise RuntimeError('No unique candidates')
    if not install:
        (out/'dbpath.txt').write_text(str(db),encoding='utf-8');print('BUILD ONLY',out);return
    from install import deploy
    deploy(out,project,db)
if __name__=='__main__':main()
