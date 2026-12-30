import json, csv, os, hashlib, io, uuid
from pathlib import Path
HERE=Path(__file__).resolve().parent
def load(p):
    return p.read_text(encoding='utf-8-sig')
def readj(p):return json.loads(load(p))
LOCK=readj(HERE/'locked.json')
PLANS=list(LOCK['plans'])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+'.'+uuid.uuid4().hex[:8]+'.tmp')
    with tmp.open('wb') as h:
        h.write(data);h.flush();os.fsync(h.fileno())
    os.replace(tmp,p)
def jsonout(p,data):write(p,json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False).encode())
def csvout(p,rows,cols=None):
    if not rows and not cols:return
    s=io.StringIO(newline='')
    w=csv.DictWriter(s,fieldnames=cols or list(rows[0]))
    w.writeheader();w.writerows(rows)
    write(p,s.getvalue().encode('utf-8-sig'))
