import random,math,statistics as st,zipfile
from collections import Counter
import sensors
from common import *

def med(seq):
    x=[n for n in seq if n is not None]
    return round(st.median(x),6) if x else None

def flatten(r):
    v=r['values'];cs,fs,ts=sensors.decode(r)
    active=[s for s in cs if s['phase']=='sample' and s['core'] is not None]
    counts=Counter(x['core'] for x in active)
    freqs=[x['khz'] for x in active if x['khz']]
    cpus=[t['degC_if_milli'] for t in ts if t['cpu_label'] and t['in_wrapper'] and t['degC_if_milli'] is not None]
    d={k:r[k] for k in ('batch','round','position','plan','token','pc_received')}
    d.update(status='PASS',total_ms=sum(v[8:12])/1e6,
             **dict(zip(['first_ms','index_ms','group_sort_ms','join_ms','dlopen_ms'],[x/1e6 for x in v[8:13]])),
             pid=v[13],tid=v[14] if v[14]>=0 else None,boot_ms=v[15] if v[15]>=0 else None,
             wrapper_ms=v[16]/1e6,worker_cpu_ms=v[17]/1e6 if v[17]>=0 else None,observer_status=v[18],
             start_core=cs[0]['core'],end_core=cs[-1]['core'],interior_slots=len(cs)-2,core_samples=len(active),
             core_counts=json.dumps(counts,sort_keys=True),dominant_core=counts.most_common(1)[0][0] if counts else None,
             sampled_changes=sum(x['core']!=y['core'] for x,y in zip(active,active[1:])) if len(active)>1 else None,
             freq_samples=len(freqs),native_freq_samples=sum((x['source'] or '').startswith('native') for x in active),
             worker_core_median_khz=med(freqs),hdc_core_readings_inside=sum(x['in_wrapper']==1 for x in fs),
             cpu_labeled_peak_C_if_milli=max(cpus,default=None),sensor_note=r['note'])
    for i,when in [(0,'before'),(4,'after')]:
        d['battery_C_'+when]=v[i]/10 if -500<=v[i]<=1000 else None
        for j,k in enumerate(['thermal_level','battery_pct','charge_status'],1):
            d[k+'_'+when]=v[i+j] if v[i+j]>=0 else None
    return d,cs,fs,ts

def summarize(rows,full):
    by={(r['round'],r['plan']):r['total_ms'] for r in rows}
    out=[]
    for p in PLANS:
        x=[r for r in rows if r['plan']==p]
        if not x:continue
        y=sorted(r['total_ms'] for r in x)
        d=dict(plan=p,title=LOCK['plans'][p]['title'],n=len(x),median_ms=med(y),p95_ms=y[math.ceil(.95*len(y))-1],
               median_khz=med(r['worker_core_median_khz'] for r in x),battery_C=med(r['battery_C_before'] for r in x),
               runs_with_core=sum(r['core_samples']>0 for r in x),runs_with_freq=sum(r['freq_samples']>0 for r in x),
               runs_with_cpu_temp=sum(r['cpu_labeled_peak_C_if_milli'] is not None for r in x))
        for ref in ('O3','O2'):
            gain=[100*(1-r['total_ms']/by[r['round'],ref]) for r in x]
            d['paired_vs_'+ref+'_pct']=med(gain)
            d['wins_vs_'+ref]=sum(v>0 for v in gain)
            lo=hi=None
            if full and len(x)>=24 and len(x)%6==0:
                blocks=[gain[i:i+6] for i in range(0,len(gain),6)]
                rnd=random.Random(960)
                boot=sorted(st.median(v for b in rnd.choices(blocks,k=len(blocks)) for v in b) for _ in range(4000))
                lo,hi=round(boot[99],5),round(boot[3899],5)
            d['block_lo95_'+ref]=lo;d['block_hi95_'+ref]=hi
        out.append(d)
    return sorted(out,key=lambda x:-x['paired_vs_O3_pct'])

def export(out,config):
    rows=[];cores=[];freq=[];heat=[];seen=set()
    docs=sorted(out.glob('round_*.json'))
    for i,file in enumerate(docs,1):
        group=readj(file)
        if [r['plan'] for r in group]!=config['order'][i-1]:raise ValueError('Order changed')
        for j,r in enumerate(group,1):
            if r['round']!=i or r['position']!=j or r['token'] in seen:raise ValueError('Corrupt round')
            seen.add(r['token'])
            d,c,f,h=flatten(r);rows.append(d);cores.extend(c);freq.extend(f);heat.extend(h)
    done=len(docs)==len(config['order'])
    summary=summarize(rows,done)
    csvout(out/'raw.csv',rows);csvout(out/'worker_cores.csv',cores)
    common='batch round position plan token snapshot start_boot_ms end_boot_ms offset_ms in_wrapper '
    csvout(out/'frequencies.csv',freq,(common+'core source khz').split())
    csvout(out/'temperatures.csv',heat,(common+'zone sensor raw degC_if_milli cpu_label').split())
    csvout(out/'summary.csv',summary)
    batches=[]
    for b in sorted(set(r['batch'] for r in rows)):
        batches.extend(dict(batch=b,**x) for x in summarize([r for r in rows if r['batch']==b],False))
    csvout(out/'by_batch.csv',batches)
    cov=dict(complete=done,rounds=len(docs),measurements=len(rows),
        worker_core=sum(d['core_samples']>0 for d in rows),
        worker_freq=sum(d['freq_samples']>0 for d in rows),
        direct_worker_freq=sum(d['native_freq_samples']>0 for d in rows),
        hdc_freq_in_window=sum(d['hdc_core_readings_inside']>0 for d in rows),
        battery_temp=sum(d['battery_C_before'] is not None and d['battery_C_after'] is not None for d in rows),
        thermal_level=sum(d['thermal_level_before'] is not None and d['thermal_level_after'] is not None for d in rows),
        any_zone=sum(any(t['t'] for t in r['snapshots']) for file in docs for r in readj(file)),
        cpu_temp_in_window=sum(d['cpu_labeled_peak_C_if_milli'] is not None for d in rows))
    jsonout(out/'coverage.json',cov)
    tmp=out.with_suffix('.tmp');target=out.with_suffix('.zip')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if p.suffix in ('.csv','.json'):z.write(p,p.name)
        z.write(HERE/'locked.json','locked.json')
    os.replace(tmp,target)
    print('Coverage (runs)',cov)
    if rows and any(cov[k]<len(rows) for k in ['worker_core','worker_freq','battery_temp','cpu_temp_in_window']):
        print('WARNING: incomplete telemetry. Check coverage.json. Battery and thermal level are not CPU temperature.')
    if done and not config['check']:
        for d in summary:print(d['plan'],d['median_ms'],'ms, vs O3',d['paired_vs_O3_pct'],'%, wins',d['wins_vs_O3'],'/',d['n'])
    print('Saved',target,flush=True)
