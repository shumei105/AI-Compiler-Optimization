"""Six-plan HarmonyOS retest with automatic complete-round checkpoints."""
import argparse,random,time
from common import *
from phone import Phone,HDCPATH,Lost
from report import export,flatten

def schedule(seed,batches):
    rng=random.Random(seed)
    result=[]
    for _ in range(batches):
        names=rng.sample(PLANS,6)
        block=[[names[(i+d)%6] for d in [0,1,5,2,4,3]] for i in range(6)]
        rng.shuffle(block)
        result.extend(block)
    return result

def measure_group(out,phone,a,order,i):
    for attempt in range(a.retries+1):
        partial=[]
        try:
            for j,p in enumerate(order,1):
                rec=phone.take(p)
                rec.update(round=i,batch=(i+5)//6,position=j)
                partial.append(rec)
                d=flatten(rec)[0]
                print(i or 'warmup',j,p,round(d['total_ms'],3),'ms  core',d['dominant_core'],
                      'kHz',d['worker_core_median_khz'],'bat_C',d['battery_C_before'],
                      'thermal',d['thermal_level_before'],'CPU_C?',d['cpu_labeled_peak_C_if_milli'],flush=True)
            return partial
        except BaseException as e:
            jsonout(out/('excluded_'+uuid.uuid4().hex[:10]+'.json'),dict(round=i,partial=partial,error=str(e)))
            if not isinstance(e,Lost) or attempt>=a.retries:raise
            print('Lost report. Repeating the entire round in 10 s.',e,flush=True)
            time.sleep(10)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check',action='store_true',help='Separate six-launch sensor check')
    ap.add_argument('--seed',type=int,default=96)
    ap.add_argument('--batches',type=int,default=6)
    ap.add_argument('--cooldown',type=float,default=120)
    ap.add_argument('--pause',type=float,default=2)
    ap.add_argument('--timeout',type=float,default=60)
    ap.add_argument('--retries',type=int,default=1)
    ap.add_argument('--hdc',default=HDCPATH)
    ap.add_argument('--device')
    a=ap.parse_args()
    if not 1<=a.batches<=100 or min(a.cooldown,a.pause,a.retries)<0 or a.timeout<1:ap.error('Invalid duration/count')
    stem='SQLite96_'+LOCK['tag']+'_s'+str(a.seed)
    if a.check:stem+='_check_'+time.strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:4]
    out=HERE/'results'/stem
    out.mkdir(exist_ok=True,parents=True)
    path=out/'config.json'
    order=schedule(a.seed,a.batches)
    if a.check:order=order[:1]
    cfg=dict(check=a.check,seed=a.seed,order=order,cooldown=a.cooldown,pause=a.pause,lock_hash=sha(HERE/'locked.json'),
             primary='P15 vs O3',code_hashes={p.name:sha(p) for p in sorted(HERE.glob('*.py'))+sorted((HERE/'overlay').glob('*.*')) if p.is_file()})
    if path.exists():
        old=readj(path)
        if any(old.get(k)!=v for k,v in cfg.items()):raise ValueError('Run settings changed. Use a fresh --seed.')
        if len(list(out.glob('round_*.json')))==len(order):
            print('Already complete. To run independently change --seed.');export(out,old);return
    phone=Phone(a)
    cfg.update(phone=phone.ident,sensors=phone.caps)
    if path.exists() and cfg!=old:raise ValueError('Device or sensor mode changed. Reconnect, or change --seed.')
    jsonout(path,cfg)
    print('Output',out,'rounds',len(order),flush=True)
    try:
        n=len(list(out.glob('round_*.json')))
        if n:export(out,cfg)
        if not a.check:
            if n and n%6==0:
                print('Resume cooldown',a.cooldown,'s',flush=True);time.sleep(a.cooldown)
            warm=measure_group(out,phone,a,random.Random(a.seed+500+n).sample(PLANS,6),0)
            jsonout(out/('warmup_'+uuid.uuid4().hex[:10]+'.json'),warm)
            time.sleep(a.pause)
        for i in range(n+1,len(order)+1):
            if i>n+1:
                if (i-1)%6==0:
                    export(out,cfg)
                    print('Cooldown',a.cooldown,'s. Keep phone unlocked.',flush=True)
                    time.sleep(a.cooldown)
                else:time.sleep(a.pause)
            group=measure_group(out,phone,a,order[i-1],i)
            jsonout(out/f'round_{i:03}.json',group)
    finally:export(out,cfg)
if __name__=='__main__':main()
