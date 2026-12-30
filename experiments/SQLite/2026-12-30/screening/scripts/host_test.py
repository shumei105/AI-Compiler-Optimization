"""Linux host only. Run the linked drivers without HarmonyOS, one child per plan."""
import ctypes as c
import json,subprocess,sys,tempfile
from pathlib import Path
from fixture import HERE,sha
if len(sys.argv)==1:
    root=sorted((HERE/'host_builds').glob('*/manifest.json'))[-1].parent
    for p in json.loads((root/'manifest.json').read_text(encoding='utf-8'))['active']:
        subprocess.run([sys.executable,__file__,str(root),p],check=True)
else:
    root,p=Path(sys.argv[1]),sys.argv[2]
    m=json.loads((root/'manifest.json').read_text())
    db=Path((root/'dbpath.txt').read_text(encoding='utf-8'))
    if sha(db)!=m['data']['db_sha256']:raise ValueError('DB mismatch')
    so=c.CDLL(str(root/'libs'/('libsql95_'+p.lower()+'.so')))
    so.sqlite94_id.restype=c.c_char_p
    if so.sqlite94_id().decode()!=m['tag']+'_'+p:raise ValueError('Wrong .so')
    v=(c.c_int64*4)();msg=c.create_string_buffer(256)
    so.sqlite94_run.argtypes=[c.c_char_p,c.c_char_p,c.POINTER(c.c_int64),c.c_char_p,c.c_size_t]
    with tempfile.TemporaryDirectory() as tmp:
        ret=so.sqlite94_run(bytes(db),tmp.encode(),v,msg,256)
        if ret or min(v)<=0:raise RuntimeError(msg.value)
    print('HOST EXACT PASS',p,'4 queries')
