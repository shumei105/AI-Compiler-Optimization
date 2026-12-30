"""Design matrix. IDs index the readable labels and exact build recipes."""
import csv,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
HOT='btree vdbe vdbesort pcache1 vdbeaux util vdbemem func pager pcache'.split()
BASE=['O2','O3','IR2','IR3']
PLANS={}
def add(key,title,group,base,override):
    assert key not in PLANS and all(u in HOT for u in override)
    PLANS[key]=dict(title=title,group=group,base=base,overrides=override)
def recipe(key,u):
    p=PLANS[key];b=p['base']
    if u in p['overrides']:return p['overrides'][u]
    if b.startswith('IR') and u in HOT:return 'default<O'+b[-1]+'>'
    return 'O'+b[-1]
for k in BASE:
    add(k,('十热点独立 IR 流程 ' if k.startswith('IR') else '全库直接编译 ')+k,'对照',k,{})
def put(title,group,base,override):
    add('P%02d'%(len(PLANS)-3),title,group,base,override)
def allof(units,mode):
    return dict.fromkeys(units.split(),mode)
# First measure the benefit and cost of selecting optimization levels by translation unit.
for title,base,units,level in [
 ('仅排序升至 O3','O2','vdbesort','O3'),
 ('仅 B 树升至 O3','O2','btree','O3'),
 ('仅解释器升至 O3','O2','vdbe','O3'),
 ('排序、B 树和解释器升至 O3','O2','btree vdbe vdbesort','O3'),
 ('十热点升至 O3，其他保留 O2','O2',' '.join(HOT),'O3'),
 ('解释器改用 O2','O3','vdbe','O2'),
 ('解释器和辅助逻辑优先体积','O3','vdbe vdbeaux','Os'),
 ('排序和 B 树保留 O3，缓存层改用 Os','O3','pcache1 pcache pager','Os')]:
    put(title,'分模块优化级别',base,allof(units,level))
D='default<O3>'
def custom(title,units,before='',after='',level='O3'):
    group=['分支与控制流','访存与冗余','跨函数与内联','循环与向量化','整数、地址与代码布局'][(len(PLANS)-12)//8]
    pipeline=','.join(p for p in (before,'default<'+level+'>',after) if p)
    put(title,group,'IR3',allof(units,pipeline))
def f(s):return 'function('+s+')'
# P09..P16
custom('解释器分支范围传播','vdbe',f('mem2reg,sccp,correlated-propagation,constraint-elimination'),f('adce'))
custom('B 树条件跳转与约束消除','btree',f('sroa,jump-threading,correlated-propagation'),f('constraint-elimination'))
custom('排序比较分支合并','vdbesort',f('mem2reg,mergeicmps,simplifycfg<hoist-common-insts;sink-common-insts>'),f('instsimplify'))
custom('解释器分发表与查找表','vdbe',f('mem2reg,simplifycfg<switch-to-lookup;switch-range-to-icmp>'),f('speculative-execution'))
custom('绕开解释器查找表转换','vdbe',f('mem2reg,lower-expect,simplifycfg<no-switch-to-lookup;forward-switch-cond>'),f('jump-threading,adce'))
custom('缓存热路径尾调用消除','pcache1 pager',f('sroa,tailcallelim,sccp'),f('jump-threading'))
custom('解释器调用点拆分','vdbe',f('sroa,callsite-splitting,correlated-propagation'),f('bdce'))
custom('B 树冷热路径分离','btree',f('mem2reg,sccp,adce'),'hotcoldsplit,globaldce')
# P17..P24
custom('B 树基于 MemorySSA 的公共表达式消除','btree',f('sroa,early-cse<memssa>,mldst-motion'),f('dse'))
custom('排序器新全局值编号','vdbesort',f('mem2reg,newgvn,adce'),f('gvn-hoist'))
custom('页面缓存消除重复加载','pcache1 pcache',f('sroa,gvn<pre;load-pre>,dse'),f('gvn-sink'))
custom('序列化与内存复制简化','vdbeaux vdbemem',f('sroa,memcpyopt,dse'),f('mldst-motion,memcpyopt'))
custom('排序公共运算上提和下沉','vdbesort',f('mem2reg,gvn-hoist,gvn-sink'),f('dse'))
custom('B 树保留加载时机','btree',f('mem2reg,gvn<no-load-pre>,mldst-motion<no-split-footer-bb>'),f('sink'))
custom('解释器内存冗余与死位消除','vdbe',f('sroa,early-cse<memssa>,dse,bdce'),f('gvn-sink'))
custom('页管理和缓存新值编号','pager pcache1',f('sroa,newgvn,memcpyopt'),f('adce'))
# P25..P32
custom('B 树内部函数参数提升','btree','function(sroa),cgscc(function-attrs,argpromotion),deadargelim','globaldce')
custom('排序器先行内联','vdbesort','function(mem2reg),cgscc(inline),ipsccp','globaldce')
custom('解释器部分内联','vdbe','function(sroa),partial-inliner,ipsccp','deadargelim')
custom('变量长度整数跨过程常量传播','util vdbeaux','function(mem2reg),ipsccp,globalopt,deadargelim','constmerge')
custom('缓存函数属性与提前内联','pcache1 pcache','inferattrs,function(sroa),cgscc(function-attrs,inline),rpo-function-attrs','globaldce')
custom('B 树模块内联与间接调用传播','btree','function(mem2reg),called-value-propagation,module-inline','globalopt')
custom('聚合函数特化','func vdbemem','function(sroa),ipsccp,function-specialization','globaldce,constmerge')
custom('解释器控制内联体积','vdbe vdbeaux','function(mem2reg),scc-oz-module-inliner,deadargelim','mergefunc')
# P33..P40
custom('排序循环旋转和循环不变量外提','vdbesort',f('mem2reg,loop-simplify,loop-mssa(loop-rotate,licm)'),f('loop-sink'))
custom('B 树归纳变量与循环删除','btree',f('mem2reg,loop-simplify,lcssa,loop(indvars,loop-deletion)'),f('loop-load-elim'))
custom('排序循环分支外提','vdbesort',f('sroa,loop-mssa(loop-rotate,licm,simple-loop-unswitch<nontrivial>)'),f('gvn-hoist,adce'))
custom('排序部分展开与余数循环','vdbesort',f('mem2reg,loop-unroll<O3;partial;runtime;full-unroll-max=8>'),f('vector-combine'))
custom('B 树限制展开与循环内加载','btree',f('sroa,loop-unroll<O2;no-runtime;no-partial;full-unroll-max=4>'),f('loop-load-elim'))
custom('排序访存向量化','vdbesort',f('sroa,loop-distribute,loop-vectorize'),f('load-store-vectorizer,vector-combine'))
custom('缓存与页访问预取','pager pcache1',f('mem2reg,loop-mssa(loop-rotate,licm),loop-data-prefetch'),f('slp-vectorizer'))
custom('解码循环惯用法与标量打包','util vdbeaux',f('sroa,loop(loop-idiom,loop-instsimplify,loop-simplifycfg)'),f('slp-vectorizer,vector-combine,gvn-sink'))
# P41..P48
custom('变长整数位运算简化','util vdbeaux',f('mem2reg,aggressive-instcombine,bdce'),f('instsimplify'))
custom('B 树寻址偏移分解与强度削减','btree',f('sroa,separate-const-offset-from-gep,slsr'),f('nary-reassociate'))
custom('排序索引表达式重排','vdbesort',f('mem2reg,reassociate,nary-reassociate,slsr'),f('consthoist'))
custom('聚合算术与除余配对','func util',f('mem2reg,reassociate,div-rem-pairs,aggressive-instcombine'),f('bdce'))
custom('解释器公共代码与常量提升','vdbe',f('mem2reg,simplifycfg<hoist-common-insts>,gvn-hoist'),f('consthoist'))
custom('排序器压缩与合并函数','vdbesort',f('mem2reg,mergereturn,instsimplify'),'mergefunc,constmerge','Os')
custom('B 树代码下沉与相似比较合并','btree',f('sroa,mergeicmps,sink'),f('simplifycfg<sink-common-insts>,dce'))
custom('解释器精简控制流和重复函数','vdbe',f('sroa,sccp,adce'),'globaldce,mergefunc','Os')
# P49..P56: compose disjoint modules. No pipeline concatenation.
for name,parts in [
 ('关联查询：B 树访存、解释器分支、缓存加载',[17,9,19]),
 ('排序与解释器联合内联',[26,27]),
 ('排序比较、B 树约束和变长整数',[11,10,41]),
 ('关联查询：B 树参数提升和页缓存',[25,24,28]),
 ('循环与寻址：排序外提、B 树偏移、解码',[35,42,40]),
 ('分组聚合：排序打包、聚合算术、解释器访存',[38,44,23]),
 ('控制代码体积：解释器、排序和缓存',[48,46,29]),
 ('冷热路径：排序展开、B 树冗余、缓存尾调用',[36,22,14])]:
    changes={}
    for number in parts:
        new=PLANS['P%02d'%number]['overrides']
        assert not set(changes)&set(new)
        changes.update(new)
    put(name,'多模块组合','IR3',changes)
PRIORITY='P04 P05 P09 P17 P26 P33 P49 P51'.split()
def names():
    found=set()
    for info in PLANS.values():
        for seq in info['overrides'].values():
            if seq in ('O2','O3','Os'):continue
            for name in re.findall('[a-z][a-z0-9-]*',re.sub('<[^>]+>','',seq)):
                if name not in {'default','function','cgscc','loop','loop-mssa'}:found.add(name)
    return sorted(found)
def export():
    with (HERE/'Pass_Catalog.csv').open('w',encoding='utf-8-sig',newline='') as h:
        w=csv.writer(h);w.writerow(['编号','首批建议','名称','类别','基底','覆盖模块及执行顺序'])
        for k,t in PLANS.items():
            w.writerow([k,'是' if k in PRIORITY else '',t['title'],t['group'],t['base'],' | '.join(u+'.c = '+v for u,v in t['overrides'].items()) or '使用基底'])
    (HERE/'plans.json').write_text(json.dumps(dict(hot=HOT,priority=PRIORITY,plans=PLANS,explicit_passes=names()),ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':
    export()
    print(len(PLANS),len(names()),names())
