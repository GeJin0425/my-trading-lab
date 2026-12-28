from model import *
from itertools import combinations,product
def combos(ids):
    return [''.join(t) for n in range(1,len(ids)+1) for t in combinations(ids,n)]
def universe():
    # 原条件完整子集。另用 L 替换 B1 与 B2，两种冷静期，再加少量独立技术基准。
    seen=set();g={}
    def put(code,name,arg):
        sig=tuple(sorted(arg.items()))
        if sig in seen:return
        seen.add(sig);g[code]=(name,arg)
    for k,(name,kw) in rules().items():
        if len(k)==1:put(k,name,kw)
    for e,s,w in product(combos('123')+['L','L3'],combos('1234')+['R','R3','H'],[0,12]):
        for z in ([False,True] if ('2' in e or '3' in e) and 'L' not in e else [False]):
            code='s'+e+'_'+s+'_'+str(w)+('z' if z else '')
            put(code,'删减组合',dict(entry=e,exit=s,wait=w,filter=z))
    # 纯均线偏离率两阈值，经济含义明确的粗网格，不按结果加密
    for lower,hi,wait in product([-2.5,0,1,2.5],[4,6,8,10],[0,12]):
        if lower==-2.5 and hi==6 and wait==0: continue
        if lower==1 and hi==6:continue
        put('d%g_%g_%d'%(lower,hi,wait),'双阈值',dict(entry='L',exit='H',wait=wait,filter=False,lower=lower,hi=hi))
    return g
if __name__=='__main__':
    g=universe()
    f=pd.DataFrame({k:signal(**arg) for k,(name,arg) in g.items()},index=days)
    out,vs,vl=summarize(f)
    out.insert(0,'n',[count(**k) for _,k in g.values()])
    out.insert(1,'name',[n for n,_ in g.values()])
    out['all_pass']=out.live_pass&out.long_pass&out.early_pass&out.late_pass
    out['minbuffer']=np.array([out[c]-out.loc['M',c]+(.01 if 'CAGR' in c else .02) for c in out.columns if '_CAGR' in c or '_MDD' in c]).min(axis=0)
    out['passed2']=out.live_pass&out.long_pass
    print(len(g),f.T.drop_duplicates().shape[0],out.all_pass.sum(),out.passed2.sum())
    print(out[out.all_pass].sort_values(['n','minbuffer'],ascending=[True,False]).iloc[:16,:10].round(4).to_string())
    print(out[out.passed2].sort_values(['n','minbuffer'],ascending=[True,False]).iloc[:16,:10].round(4).to_string())
    save(out,'screen')
