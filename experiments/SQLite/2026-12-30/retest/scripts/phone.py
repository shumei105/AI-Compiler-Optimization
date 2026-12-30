import re,subprocess,shutil,time
from common import *
import sensors
HDCPATH=r'D:\DevEco Studio\sdk\default\openharmony\toolchains\hdc.exe'
class Lost(Exception):pass

def parse(log,token,plan):
    for line in reversed(log.splitlines()):
        if 'SQL96_ERR '+token+' ' in line:raise RuntimeError('Device validation failed: '+line)
        if 'SQL96_OK '+token+' ' not in line:continue
        m=re.search(r'SQL96_OK '+token+r' (\S+) (\S+) (\[[-0-9,\s]+\])',line)
        if not m:raise Lost('Incomplete HiLog result')
        if m[1]!=LOCK['tag'] or m[2]!=plan.lower():raise RuntimeError('Incorrect build or plan')
        v=json.loads(m[3])
        if (not 27<=len(v)<=219 or (len(v)-19)%4 or any(type(x)!=int for x in v)
            or min(v[8:12])<=0 or v[12]<0 or v[13]<=0 or v[16]<sum(v[8:12])
            or v[19]!=0 or v[-4]!=v[16]//1000000 or v[19::4]!=sorted(v[19::4])
            or any(k not in (0,1,2) for k in v[22::4])):raise RuntimeError('Invalid native report')
        return v
    return None

class Phone:
    def __init__(self,a):
        self.a=a;self.prev=None
        self.hdc=[a.hdc if Path(a.hdc).is_file() or a.hdc!=HDCPATH else shutil.which('hdc') or a.hdc]
        dev=[x.strip() for x in self.cmd('list','targets').splitlines() if x.strip() and x.strip()!='[Empty]']
        if (a.device and a.device not in dev) or (not a.device and len(dev)!=1):
            raise RuntimeError('Connect one unlocked phone, or specify --device SERIAL')
        self.hdc+=['-t',a.device or dev[0]]
        arch=self.shell('uname -m');api=self.shell('param get const.ohos.apiversion')
        if 'aarch64' not in arch or not api.isdigit():raise RuntimeError('Check ABI and API')
        self.ident=dict(arch=arch,api=api,device_sha256=hashlib.sha256(self.hdc[-1].encode()).hexdigest())
        self.caps=sensors.probe(self.shell)
        self.script=sensors.command(**self.caps)
        print(arch,'API',api,'build expected',LOCK['tag'],'HDC sensor access',self.caps,flush=True)
    def cmd(self,*args):
        try:
            r=subprocess.run(self.hdc+list(args),capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=20)
        except subprocess.TimeoutExpired as e:raise Lost('HDC timeout') from e
        if r.returncode:raise Lost('HDC returned '+str(r.returncode))
        return r.stdout.strip()
    def shell(self,s):return self.cmd('shell',s)
    def take(self,plan):
        bundle=LOCK['bundle'];token=uuid.uuid4().hex
        stop=self.shell('aa force-stop '+bundle)
        if 'success' not in stop.lower() and re.fullmatch(r'\d+(?:\s+\d+)*',self.shell('pidof '+bundle+' || true')):
            raise Lost('App still running')
        time.sleep(0.35)
        start=self.shell(f'aa start -a EntryAbility -b {bundle} --ps sq95_plan {plan.lower()} --ps sq95_token {token}')
        if re.search(r'\b(error|fail|failed|failure)\b',start,re.I):raise Lost('aa start: '+start)
        deadline=time.monotonic()+self.a.timeout
        snapshots=[];note=''
        if self.script:
            try:
                snapshots=sensors.parse(self.shell(self.script))
                if not snapshots:note='no snapshots'
            except Lost:note='sensor command failed'
        else:time.sleep(1.45)
        while True:
            v=parse(self.shell('hilog -x -T SqlBench96'),token,plan)
            if v is not None:
                if self.prev==v[13]:raise RuntimeError('Application PID repeated')
                self.prev=v[13]
                return dict(plan=plan,token=token,values=v,snapshots=snapshots,note=note,
                            pc_received=time.strftime('%Y-%m-%dT%H:%M:%S%z'))
            if time.monotonic()>=deadline:raise Lost('No SQL96_OK. Check V9.6 screen, Run entry, keep phone unlocked.')
            time.sleep(.5)
