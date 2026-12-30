"""Patch only the experiment sources and dedicated resources in SQLiteBench94."""
import json,shutil,sys
from fixture import HERE,sha
from pathlib import Path

def deploy(out,project,db):
    m=json.loads((out/'manifest.json').read_text(encoding='utf-8'))
    main=project/'entry/src/main'
    dest={'EntryAbility.ets':'ets/entryability/EntryAbility.ets','Index.ets':'ets/pages/Index.ets',
          'index.d.ts':'cpp/types/libentry/index.d.ts','napi_init.cpp':'cpp/napi_init.cpp','CMakeLists.txt':'cpp/CMakeLists.txt'}
    files={main/rel:HERE/'overlay'/fn for fn,rel in dest.items()}
    for path in files:
        if not path.is_file():raise FileNotFoundError(path)
    libdir=project/'entry/libs/arm64-v8a'
    files.update({libdir/p.name:p for p in (out/'libs').glob('*.so')})
    files[main/'resources/rawfile/sql94/events.db']=db
    config=out/'Sql95Config.ets'
    d=m['data']
    config.write_text(f"""export const BUILD: string = '{m["tag"]}';
export const DBHASH: string = '{d["db_sha256"]}';
export const LENGTH: number = {d["bytes"]};
export const ROWS: number = {d["rows"]};
export const MODE: string = '{len(m["active"])} plans';
""",encoding='utf-8')
    files[main/'ets/pages/Sql95Config.ets']=config
    backup=out/'backup'
    meta=dict(project=str(project),files={})
    for dst,src in files.items():
        prev=sha(dst) if dst.is_file() else None
        if prev:
            b=backup/dst.relative_to(project);b.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(dst,b)
        meta['files'][str(dst.relative_to(project))]=[prev,sha(src)]
    (out/'restore.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    touched=[]
    try:
        for dst,src in files.items():
            dst.parent.mkdir(parents=True,exist_ok=True);touched.append(dst)
            shutil.copyfile(src,dst)
            if sha(src)!=sha(dst):raise IOError(dst)
    except BaseException:
        for dst in reversed(touched):
            b=backup/dst.relative_to(project)
            if b.exists():shutil.copyfile(b,dst)
            else:dst.unlink(missing_ok=True)
        raise
    pointer=HERE/'latest_build.txt'
    if pointer.exists():shutil.copyfile(pointer,out/'previous.txt')
    pointer.write_text(str(out),encoding='utf-8')
    print('INSTALL PASS (project files)',m['bundle'],m['tag'],'\nBackup:',backup,'\nDevEco: Rebuild and Run entry.')
def restore():
    ptr=HERE/'latest_build.txt'
    out=Path(ptr.read_text(encoding='utf-8'))
    meta=json.loads((out/'restore.json').read_text(encoding='utf-8'))
    project=Path(meta['project'])
    for name,(old,new) in meta['files'].items():
        if Path(name).is_absolute() or '..' in Path(name).parts or Path(name).parts[0]!='entry':raise ValueError(name)
        if sha(project/name)!=new or (old and sha(out/'backup'/name)!=old):
            raise ValueError('Changed since installation. Review manually: '+name)
    for name,(old,new) in meta['files'].items():
        if old:shutil.copyfile(out/'backup'/name,project/name)
        else:(project/name).unlink()
    if (out/'previous.txt').exists():shutil.copyfile(out/'previous.txt',ptr)
    else:ptr.unlink()
    print('Previous project files restored. Rebuild and Run entry.')
if __name__=='__main__':
    if sys.argv[1:]==['--restore']:restore()
    else:print('Use python install.py --restore to revert the last deployment.')
