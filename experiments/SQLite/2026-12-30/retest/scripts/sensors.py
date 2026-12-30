"""Read-only device snapshots. Keep device boot times, not PC receipt times."""
import re
CLOCK='u=-; read u rest 2>/dev/null < /proc/uptime || u=-; echo'
FREQ='''for d in /sys/devices/system/cpu/cpu[0-9]*/cpufreq; do
 c=${d%/cpufreq}; c=${c##*cpu};
 for k in cpuinfo_cur_freq scaling_cur_freq; do
  if read v 2>/dev/null < $d/$k && [ "$v" -gt 0 ] 2>/dev/null; then echo F $c $k $v; break; fi;
 done;
done'''
TEMP='''for z in /sys/class/thermal/thermal_zone*; do
 if read t 2>/dev/null < $z/temp; then
  read n 2>/dev/null < $z/type || n=unknown; echo T ${z##*/} $t "$n";
 fi;
done'''
def command(mode,thermal,probe=False):
    if mode=='off' and not thermal:return ''
    parts=[CLOCK+' B $u']
    if mode=='sysfs':parts.append(FREQ)
    if mode=='hidumper':parts.append('hidumper --cpufreq 2>/dev/null')
    if thermal=='both':parts.append(TEMP)
    if thermal in ('service','both'):
        dump='hidumper -s 3303 -a -t 2>/dev/null'
        if probe:parts.append(dump)
        elif mode=='sysfs':
            parts.append('case $i in 1|5|9) '+dump+' ;; esac')
        else:parts.append(dump)
    elif thermal:parts.append(TEMP)
    parts.append(CLOCK+' E $u')
    once='; '.join(parts).replace('\n',' ')
    if probe:return once
    count,delay=(3,'0.42') if mode=='hidumper' else (13,'0.12') if mode=='sysfs' else (3,'0.45')
    return 'for i in '+ ' '.join(map(str,range(count)))+'; do '+once+'; sleep '+delay+'; done'
def ms(s):
    return round(float(s)*1000) if re.fullmatch(r'\d+(?:\.\d+)?',s) else None
def parse(text):
    result=[];snap=None;key=None;zone=None
    for ln in text.splitlines():
        ln=ln.strip()
        if ln.startswith('B '):
            snap=dict(start=ms(ln[2:]),end=None,f=[],t=[]);key=None;zone=None
            result.append(snap);continue
        if snap is None:continue
        if ln.startswith('E '):
            snap['end']=ms(ln[2:]);snap=None;continue
        m=re.fullmatch(r'F (\d+) (cpuinfo_cur_freq|scaling_cur_freq) (\d+)',ln)
        if m:
            if 0<int(m[3])<20000000:snap['f'].append([int(m[1]),m[2],int(m[3])])
            continue
        m=re.fullmatch(r'T (thermal_zone\d+) (-?\d+) (.+)',ln)
        if m:
            snap['t'].append([m[1],m[3],int(m[2])]);continue
        m=re.fullmatch(r'Type\s*:\s*([\w. -]+)',ln,re.I)
        if m:zone=m[1];continue
        m=re.fullmatch(r'Temperature\s*:\s*(-?\d+)',ln,re.I)
        if zone and m:
            snap['t'].append(['ThermalService',zone,int(m[1])]);zone=None;continue
        m=re.search(r'/cpu(\d+)/cpufreq/(cpuinfo_cur_freq|scaling_cur_freq)\b',ln)
        if m:key=(int(m[1]),'hidumper_'+m[2]);continue
        if key and re.fullmatch(r'\d+',ln) and 0<int(ln)<20000000:
            snap['f'].append([*key,int(ln)])
        if ln:key=None
    return result
def probe(shell):
    def get(mode,therm):
        try:return parse(shell(command(mode,therm,True)))
        except Exception:return []
    x=get('sysfs',True)
    mode='sysfs' if any(s['f'] for s in x) else 'off'
    therm='sysfs' if any(s['t'] for s in x) else False
    if not any('cpu' in t[1].lower() for s in x for t in s['t']):
        service=get('off','service')
        if therm and any('cpu' in t[1].lower() for s in service for t in s['t']):therm='both'
        if not therm and any(s['t'] for s in service):therm='service'
    if mode=='off' and any(s['f'] for s in get('hidumper',False)):mode='hidumper'
    return dict(mode=mode,thermal=therm)
def inside(s,boot,wall):
    a,b=s['start'],s['end']
    if boot<0 or a is None or b is None or b<a:return None,None
    return (a+b)/2-boot,int(boot<=a<=b<=boot+wall)
def decode(record):
    v=record['values'];boot=v[15];wall=v[16]/1e6
    ids={k:record[k] for k in ('batch','round','position','plan','token')}
    freq=[];heat=[];cores=[]
    for i,s in enumerate(record['snapshots']):
        off,active=inside(s,boot,wall)
        ref=dict(**ids,snapshot=i,start_boot_ms=s['start'],end_boot_ms=s['end'],offset_ms=off,in_wrapper=active)
        for c,k,f in s['f']:freq.append(dict(**ref,core=c,source=k,khz=f))
        for z,n,t in s['t']:
            # Convert only plausible millidegrees. Keep raw values and type.
            heat.append(dict(**ref,zone=z,sensor=n,raw=t,degC_if_milli=t/1000 if 1000<=t<=150000 else None,
                             cpu_label=int('cpu' in n.lower())))
    for i in range(19,len(v),4):
        dt,c,f,k=v[i:i+4]
        phase='start' if i==19 else 'end' if i==len(v)-4 else 'sample'
        src={0:None,1:'native_cpuinfo_cur_freq',2:'native_scaling_cur_freq'}[k]
        delta=None
        if c>=0 and f<1:
            near=[x for x in freq if x['in_wrapper'] and x['core']==c and abs(dt-x['offset_ms'])<=100]
            if near:
                x=min(near,key=lambda x:abs(dt-x['offset_ms']))
                src='near_'+x['source'];f=x['khz'];delta=x['offset_ms']-dt
        cores.append(dict(**ids,phase=phase,offset_ms=dt,core=c if c>=0 else None,
                         khz=f if f>0 else None,source=src,match_delta_ms=delta))
    return cores,freq,heat
