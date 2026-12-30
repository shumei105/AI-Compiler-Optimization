"""Device transport and token, build, plan, PID and native timing checks."""
import json, hashlib, os, re, subprocess, shutil, time, uuid
from pathlib import Path
from fixture import ORDER
METRICS=[k+'_ns' for k in ORDER+['dlopen']]
HDCPATH=r'D:\DevEco Studio\sdk\default\openharmony\toolchains\hdc.exe'
def readj(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))
def atomic(p,data):
    tmp=p.with_name('.'+p.name+'.'+uuid.uuid4().hex[:8]+'.tmp')
    with tmp.open('wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp,p)
def writej(p,obj):
    atomic(p,json.dumps(obj,ensure_ascii=False,indent=2).encode())
class Lost(Exception):
    """A missing report or transport error. Never used for a validation failure."""

def parse(log,token,tag,p):
    for line in reversed(log.splitlines()):
        if 'SQL95_ERR '+token+' ' in line:raise RuntimeError('Phone error: '+line)
        if 'SQL95_OK '+token+' ' not in line:continue
        m=re.search(r'SQL95_OK '+token+r' (\S+) (\S+) (\[[0-9,\s]+\])',line)
        if not m:raise RuntimeError('Incomplete result: '+line)
        if (m[1],m[2])!=(tag,p.lower()):raise RuntimeError('Different build or plan. Restore the original signed app. '+line)
        v=json.loads(m[3])
        if len(v)!=6 or any(type(x)!=int or x<0 for x in v) or not v[5] or not min(v[:4]):
            raise RuntimeError('Invalid native timings')
        return v
    return None

def phone(a,settings,m,inv,session):
    hdc=[a.hdc if Path(a.hdc).is_file() or a.hdc!=HDCPATH else shutil.which('hdc') or a.hdc]
    def cmd(*args):
        try:
            r=subprocess.run(hdc+list(args),capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=20)
        except subprocess.TimeoutExpired as e:raise Lost('hdc command timeout: '+args[-1]) from e
        if r.returncode:raise Lost((r.stdout+' '+r.stderr)[-1000:])
        return r.stdout.strip()
    devices=[x.strip() for x in cmd('list','targets').splitlines() if x.strip() and x.strip()!='[Empty]']
    if (a.device and a.device not in devices) or (not a.device and len(devices)!=1):
        raise RuntimeError('Connect the same unlocked phone. If multiple, specify --device SERIAL.')
    hdc.extend(['-t',a.device or devices[0]])
    def shell(s):return cmd('shell',s)
    arch=shell('uname -m');api=shell('param get const.ohos.apiversion')
    if 'aarch64' not in arch or not api.isdigit():
        raise RuntimeError('Device ABI/API changed')
    serial_hash=hashlib.sha256(hdc[-1].encode()).hexdigest()
    key=session.parent.parent/'device.json'
    current=dict(arch=arch,api=api,device_sha256=serial_hash)
    if key.exists() and readj(key)!=current:raise RuntimeError('Device changed since this run')
    writej(key,current)
    bundle=m['bundle'];tag=m['tag']
    print('Device',arch,'API',api,'app',bundle,'expected build',tag,flush=True)
    prev=None
    def measure(p,label):
        nonlocal prev
        token=uuid.uuid4().hex
        start='';log='';stop=''
        try:
            stop=shell('aa force-stop '+bundle)
            if 'success' not in stop.lower() and re.fullmatch(r'\d+(?:\s+\d+)*',shell('pidof '+bundle+' || true')):
                raise Lost('App still running after force-stop')
            time.sleep(.35)
            start=shell(f'aa start -a EntryAbility -b {bundle} --ps sq95_plan {p.lower()} --ps sq95_token {token}')
            if re.search(r'\b(error|fail|failed|failure)\b',start,re.I):raise Lost('aa start: '+start)
            until=time.monotonic()+a.timeout
            while True:
                log=shell('hilog -x -T SqlBench95')
                v=parse(log,token,tag,p)
                if v is not None:
                    if prev==v[5]:raise RuntimeError('Same PID as previous sample')
                    prev=v[5]
                    return dict(plan=p,variant=inv[p]['base'],pid=v[5],status='PASS',total_ns=sum(v[:4]),
                                **dict(zip(METRICS,v[:5])))
                if time.monotonic()>=until:raise Lost('No matching hilog token in '+str(a.timeout)+' seconds')
                time.sleep(.35)
        except Exception as exc:
            try:pid=shell('pidof '+bundle+' || true')
            except Exception:pid='unavailable'
            writej(session/(label+'_'+p+'_error.json'),dict(when=time.strftime('%Y-%m-%d %H:%M:%S'),
                plan=p,token=token,error=str(exc),stop=stop,start=start,pid=pid,hilog_tail=log[-5000:]))
            raise
    return measure

