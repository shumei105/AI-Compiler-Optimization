"""Keep V9.5 SQLite libraries and the signed project. Change only the two measurement files."""
from common import *
import argparse,re,time
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project',type=Path,default=Path(r'D:\AI-Compiler\SQLiteBench94'))
    ap.add_argument('--restore',action='store_true')
    ap.add_argument('--check-only',action='store_true')
    a=ap.parse_args();root=a.project.resolve()
    main=root/'entry/src/main'
    dst={'Index.ets':main/'ets/pages/Index.ets','napi_init.cpp':main/'cpp/napi_init.cpp'}
    bak=HERE/'backup'/LOCK['tag']
    if a.restore:
        meta=readj(bak/'files.json')
        if meta['root']!=str(root):raise ValueError('Project path changed')
        for n,p in dst.items():
            if sha(p)!=meta['new'][n] or sha(bak/n)!=meta['old'][n]:raise ValueError('File changed. Review backup: '+n)
        for n,p in dst.items():write(p,(bak/n).read_bytes())
        print('V9.5 restored. Rebuild and Run entry.');return
    app=load(root/'AppScope/app.json5')
    if not re.search(r"""["']?bundleName["']?\s*:\s*["']com\.example\.sqlitebench94["']""",app):
        raise ValueError('Expected SQLiteBench94')
    cfg=load(main/'ets/pages/Sql95Config.ets')
    if LOCK['tag'] not in cfg or LOCK['db'] not in cfg:raise ValueError('Expected build '+LOCK['tag']+'. Do not mix builds.')
    if sha(main/'resources/rawfile/sql94/events.db')!=LOCK['db']:raise ValueError('Different database')
    if 'sq95_plan' not in load(main/'ets/entryability/EntryAbility.ets'):raise ValueError('EntryAbility changed')
    for p,l in LOCK['libs'].items():
        file=root/'entry/libs/arm64-v8a'/l['library']
        if sha(file)!=l['sha256']:raise ValueError('Different binary: '+str(file))
        print('SHA256 OK',p)
    new={n:sha(HERE/'overlay'/n) for n in dst}
    old={n:sha(p) for n,p in dst.items()}
    if old==new:print('Patch already installed. Rebuild and Run entry.');return
    if 'Sql95Config' not in load(dst['Index.ets']) or 'sqlite94_run' not in load(dst['napi_init.cpp']):raise ValueError('Unexpected project files')
    if a.check_only:print('V9.5 source check passed.');return
    meta=dict(root=str(root),new=new,old=old)
    if (bak/'files.json').is_file() and readj(bak/'files.json')!=meta:raise ValueError('Existing backup differs. No change.')
    for n,p in dst.items():write(bak/n,p.read_bytes())
    jsonout(bak/'files.json',meta)
    try:
        for n,p in dst.items():
            write(p,(HERE/'overlay'/n).read_bytes())
            if sha(p)!=new[n]:raise IOError(n)
    except BaseException:
        for n,p in dst.items():write(p,(bak/n).read_bytes())
        raise
    print('INSTALL PASS V9.6 /',LOCK['tag'],'Backup',bak)
    print('DevEco Studio: Rebuild Project and Run entry on the same phone.')
if __name__=='__main__':main()
