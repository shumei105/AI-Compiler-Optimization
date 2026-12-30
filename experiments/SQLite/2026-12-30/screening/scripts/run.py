"""SQLite V9.5: fresh process per observation. Same command resumes a stopped run."""
import argparse,csv,io,math,random,shutil,statistics as st,time,uuid,json
from pathlib import Path
from catalog import BASE,HERE
from phone import phone,Lost,writej,readj,atomic,HDCPATH,METRICS
from fixture import ORDER,sha

def csvsave(p,rr):
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
    atomic(p,buf.getvalue().encode('utf-8-sig'))
def readrows(p):
    with p.open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))

def schedule(chosen,repeats,seed):
    """Every block contains all controls. Rotate a randomized order for position balance."""
    rng=random.Random(seed)
    groups=[chosen[i:i+8] for i in range(0,len(chosen),8)]
    blocks=[]
    for g,candidates in enumerate(groups,1):
        labels=BASE+candidates
        n=len(labels)
        for start in range(0,repeats,n):
            seq=rng.sample(labels,n)
            k=min(n,repeats-start)
            offsets=[j*n//k for j in range(k)]
            rng.shuffle(offsets)
            for i,offset in enumerate(offsets):
                blocks.append(dict(group=g,round=start+i+1,order=seq[offset:]+seq[:offset]))
    blocks.sort(key=lambda b:(b['round'],rng.random()))
    return blocks

def audit(done,sched):
    if len(done)>len(sched):raise ValueError('Too many blocks')
    for obs,b in zip(done,sched):
        if [r['plan'] for r in obs]!=b['order']:raise ValueError('Block mismatch')
        for i,r in enumerate(obs,1):
            if r['round']!=b['round'] or r['position']!=i or r['group']!=b['group'] or r['status']!='PASS':
                raise ValueError('Invalid checkpoint')
            if r['total_ns']!=sum(r[k] for k in METRICS[:4]) or min(r[k] for k in METRICS[:4])<=0:
                raise ValueError('Invalid native timing')

def summarize(done,inv):
    blocks=[{r['plan']:r for r in rows} for rows in done]
    results=[]
    for p in sorted(set().union(*(b.keys() for b in blocks))):
        subset=[b for b in blocks if p in b]
        item=inv[p]
        x=dict(plan=p,title=item['title'],base=item['base'],n=len(subset),so_bytes=int(item['bytes']),
               text_bytes=int(item['text_bytes']),size_vs_O3_pct=round(100*(int(item['bytes'])/int(inv['O3']['bytes'])-1),4))
        for k in ['total',*ORDER,'dlopen']:
            v=sorted(b[p][k+'_ns']/1e6 for b in subset)
            x[k+'_ms']=round(st.median(v),6)
            if k=='total':x['p95_ms']=round(v[math.ceil(.95*len(v))-1],6)
        for ref in BASE:
            a=[b[p]['total_ns'] for b in subset];t=[b[ref]['total_ns'] for b in subset]
            diffs=[100*(1-i/j) for i,j in zip(a,t)]
            x['paired_vs_'+ref+'_pct']=round(st.median(diffs),5)
            x['median_vs_'+ref+'_pct']=round(100*(1-st.median(a)/st.median(t)),5)
            x['wins_vs_'+ref]=sum(i<j for i,j in zip(a,t))
            if ref in ('O3','IR3'):
                x['lo95_'+ref]=x['hi95_'+ref]=''
                if len(diffs)>=12:
                    rng=random.Random(950)
                    boot=sorted(st.median(rng.choices(diffs,k=len(diffs))) for _ in range(5000))
                    x['lo95_'+ref]=round(boot[124],5);x['hi95_'+ref]=round(boot[4874],5)
        results.append(x)
    results.sort(key=lambda x:(-x['paired_vs_O3_pct'],-x['wins_vs_O3'],x['so_bytes'],x['plan']))
    return results

def choose(stage,root,m,a):
    active=[p for p in m['active'] if p not in BASE and p not in a.exclude]
    if not active:raise ValueError('No candidates')
    if stage=='manual':
        if not a.plans or not set(a.plans)<=set(active) or len(a.plans)!=len(set(a.plans)):raise ValueError('Use --plans P04 P17 ... from active non-control plans')
        return a.plans
    if stage in ['pilot','screen']:
        first=[p for p in m['priority'] if p in active]
        rest=[p for p in active if p not in first]
        random.Random(a.seed).shuffle(rest)
        return (first+rest)[:8] if stage=='pilot' else first+rest
    prev=root/('screen' if stage=='refine' else 'refine')/'complete.json'
    if not prev.is_file():raise RuntimeError('Run previous stage first: '+prev.parent.name)
    return readj(prev)['next']

def stage_run(a,root,m,inv,stage,chosen,seed,n):
    out=root/stage
    out.mkdir(exist_ok=True)
    sched=schedule(chosen,n,seed)
    spec=dict(stage=stage,tag=m['tag'],db=m['data']['db_sha256'],candidates=chosen,seed=seed,rounds=n,
              primary=chosen[0] if stage=='confirm' else None,blocks=sched,pause=a.pause)
    config=out/'schedule.json'
    if config.exists() and readj(config)!=spec:raise ValueError('Changed schedule. Use the same settings, or --seed with an unused number.')
    writej(config,spec)
    checkpoint=out/'checkpoint.json'
    done=readj(checkpoint) if checkpoint.exists() else []
    audit(done,sched)
    if (out/'complete.json').exists() and len(done)==len(sched):
        print('Already complete:',stage,out);return
    print('STAGE',stage,'candidates',len(chosen),'blocks',len(sched),'completed',len(done),'remaining measured launches',sum(len(b['order']) for b in sched[len(done):]),flush=True)
    if stage=='confirm':print('Frozen primary:',chosen[0],inv[chosen[0]]['title'])
    session=root/'sessions'/(stage+'_'+time.strftime('%Y%m%d_%H%M%S_')+uuid.uuid4().hex[:6])
    session.mkdir(parents=True)
    measure=phone(a,spec,m,inv,session)
    def sample(label,b):
        for attempt in range(1,a.retries+2):
            rr=[];name=label+'_try'+str(attempt)
            try:
                for pos,p in enumerate(b['order'],1):
                    z=measure(p,name)
                    row=dict(group=b['group'],round=b['round'],position=pos,session=session.name,**z)
                    rr.append(row)
                    csvsave(session/(name+'.csv'),rr)
                    print(stage,label,pos,p,round(z['total_ns']/1e6,3),'ms PASS',flush=True)
                return rr
            except Lost as exc:
                print('Missing response:',p,exc,flush=True)
                if attempt>a.retries:raise
                print('Retry entire block in five seconds. Keep the phone unlocked.',flush=True)
                time.sleep(5)
    try:
        # Each launch checks every query. Preflight one full unmeasured pass of the pending plans.
        pending={p for b in sched[len(done):] for p in b['order']}
        warm=[p for p in BASE+chosen if p in pending]
        for i in range(0,len(warm),4):
            sample('check%03d'%i,dict(group=0,round=0,order=warm[i:i+4]))
        for ix in range(len(done),len(sched)):
            b=sched[ix]
            rr=sample('block%03d'%(ix+1),b)
            audit([rr],[b])
            done.append(rr)
            writej(checkpoint,done)
            csvsave(out/'raw.csv',[r for block in done for r in block])
            print('SAVED',stage,ix+1,'/',len(sched),flush=True)
            if ix+1<len(sched):time.sleep(a.pause)
    except BaseException as exc:
        writej(session/'stop.json',dict(completed=len(done),error=str(exc)))
        print('Saved complete blocks. Resolve errors and rerun the same command.',session)
        raise
    audit(done,sched)
    csvsave(out/'raw.csv',[r for block in done for r in block])
    results=summarize(done,inv)
    csvsave(out/'summary.csv',results)
    ranking=[r for r in results if r['plan'] not in BASE]
    nxt=[r['plan'] for r in ranking[:(8 if stage=='screen' else 4)]] if stage in ['screen','refine'] else []
    status=dict(complete=True,stage=stage,next=nxt,primary=spec['primary'],observations=sum(map(len,done)))
    if stage=='confirm':
        row=next(r for r in ranking if r['plan']==chosen[0])
        status['primary_vs_O3']=row
        status['assessment']='positive paired interval vs O3' if row['lo95_O3']!='' and row['lo95_O3']>0 else 'no clear advantage over O3'
        print('PRIMARY',row['plan'],status['assessment'])
    writej(out/'complete.json',status)
    for r in ranking[:8]:
        print(r['plan'],r['title'],'paired reduction vs O3',r['paired_vs_O3_pct'],'%','wins',r['wins_vs_O3'],'/',r['n'])
    if nxt:print('Next:',*nxt)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--stage',choices=['pilot','screen','refine','confirm','all','manual'],default='pilot')
    ap.add_argument('--plans',nargs='+',type=str.upper,help='manual only, without controls')
    ap.add_argument('--rounds',type=int,default=32,help='manual only')
    ap.add_argument('--exclude',nargs='+',default=[],type=str.upper)
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--hdc',default=HDCPATH);ap.add_argument('--device')
    ap.add_argument('--timeout',type=float,default=60)
    ap.add_argument('--retries',type=int,default=1)
    ap.add_argument('--pause',type=float,default=2)
    ap.add_argument('--cooldown',type=float,default=60)
    ap.add_argument('--list',action='store_true')
    a=ap.parse_args()
    if not 1<=a.timeout<=600 or not 0<=a.pause<=300 or not 0<=a.cooldown<=3600 or not 0<=a.retries<=3 or not 1<=a.rounds<=200:ap.error('Check time and round settings.')
    if a.stage!='manual' and (a.plans or a.rounds!=32):ap.error('--plans and --rounds require --stage manual')
    build=Path((HERE/'latest_build.txt').read_text(encoding='utf-8').strip())
    m=readj(build/'manifest.json')
    if m['bundle']!='com.example.sqlitebench94':raise ValueError('Expected the signed V9.4 project')
    inv={r['plan']:r for r in readrows(build/'libraries.csv')}
    if set(inv)!=set(m['active']) or not set(BASE)<=set(inv):raise ValueError('Build metadata mismatch')
    if a.list:
        for k,v in inv.items():print(k,v['title'],v['base'],v['bytes'])
        print('Skipped',m['skipped']);return
    if not set(a.exclude)<=set(inv)-set(BASE):ap.error('Exclude only active candidates')
    root=HERE/'results'/('SQLite95_'+m['tag']+'_s'+str(a.seed))
    root.mkdir(parents=True,exist_ok=True)
    print('Output',root,'Data',m['data']['source'],m['data']['rows'],flush=True)
    for fn in ['manifest.json','Pass_Catalog.csv','queries.json','objects.json','libraries.csv','probe.json','errors.json']:
        if (root/fn).exists() and sha(root/fn)!=sha(build/fn):raise ValueError('Build changed: '+fn)
        shutil.copyfile(build/fn,root/fn)
    settings=root/'exclusions.json'
    if settings.exists() and readj(settings)!=sorted(a.exclude):ap.error('Use an unused --seed when changing --exclude')
    writej(settings,sorted(a.exclude))
    phases=['screen','refine','confirm'] if a.stage=='all' else [a.stage]
    for stage in phases:
        chosen=choose(stage,root,m,a)
        n,delta={'pilot':(2,95),'screen':(4,0),'refine':(12,1000),'confirm':(32,2000),'manual':(a.rounds,3000)}[stage]
        was_done=(root/stage/'complete.json').exists()
        stage_run(a,root,m,inv,stage,chosen,a.seed+delta,n)
        print('ZIP:',shutil.make_archive(str(root),'zip',root),flush=True)
        if not was_done and stage!=phases[-1]:
            print('Cooling down',a.cooldown,'s',flush=True);time.sleep(a.cooldown)
if __name__=='__main__':main()
