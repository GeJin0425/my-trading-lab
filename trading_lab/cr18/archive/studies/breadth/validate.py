from models import *
import json
focus=['base_full','smooth_full','base_vol','smooth_vol']
main=signals()
def results(test,sig=main,kwargs=None,first=start,last=end,**simkw):
    a=signals(**kwargs) if kwargs is not None else sig
    q=stats({k:run(a[k],**simkw) for k in focus},first,last)
    return q.assign(test=test)
def unit_controls():
    comp=[]
    s=main
    idx=me[mi>=pd.Timestamp(start)]
    for part,a,b in [('all',start,end),('late',cut,end),('early',start,cut)]:
        codes={k:s[k] for k in focus}
        sub=idx[(days[idx]>=pd.Timestamp(a))&(days[idx]<pd.Timestamp(b))]
        eq=s['smooth_vol'][sub].sum(axis=1).mean()
        wa,wb=s['smooth_vol'][sub].mean(axis=0)
        wt=s['smooth_full'][sub,0].mean()
        offset=wt-s['base_full'][sub,0].mean()
        # 事后仓位对照，不作可交易的预测
        codes['sameCash_base']=s['base_full']*eq
        codes['sameCash_smooth']=s['smooth_full']*eq
        codes['sameWeights']=month(wa,wb)
        codes['sameStyle']=month(wt)
        codes['base_shifted']=month((s['base_full'][me,0]+offset).clip(0,1))
        codes['sameDynamicCash_base']=s['base_full']*s['smooth_vol'].sum(axis=1)[:,None]
        codes['equal']=month(.5)
        codes['onlyDividend']=month(0.)
        codes['onlyChinext']=month(1.)
        codes['fixed35']=month(.35)
        # 截点起始的基准持有仓位上次目标按本月初重新建立。所有策略统一采用上段的原版持仓
        for key in codes:
            t=codes[key].copy()
            if key not in focus:
                t[days<pd.Timestamp(a)]=s['base_full'][days<pd.Timestamp(a)]
            codes[key]=t
        q=stats(alloc(codes),a,b)
        comp.append(q.assign(part=part,eqtarget=eq))
    df=pd.concat(comp)
    df.to_csv(root/'controls.csv',float_format='%.8f')
    return df
def robustness():
    rows=[]
    for label,kw in [('main',{}),('ma180',dict(l='180')),('ma220',dict(l='220')),('halt60',dict(l='carry')),('reconstruction',dict(red='recon')),('reportDate',dict(red='period')),('smooth2',dict(period=2)),('smooth4',dict(period=4)),('smooth6',dict(period=6)),('cap10',dict(cap=.1)),('cap20',dict(cap=.2)),('coef0.25',dict(size=.25)),('coef0.75',dict(size=.75)),('vol15',dict(target=.15)),('vol20',dict(target=.2)),('vol22',dict(target=.22))]:
        rows.append(results(label,kwargs=kw))
        rows.append(results(label+'-late',kwargs=kw,first=cut))
    for label,kw in [('fee0.03',dict(fee=.0003)),('fee0.3',dict(fee=.003)),('lag2',dict(lag=2)),('lag5',dict(lag=5))]:
        rows.append(results(label,**kw));rows.append(results(label+'-late',first=cut,**kw))
    for name,a,b in [('includeBaseBefore2012',None,end),('after2015','2015-12-31',end),('after2016','2016-12-30',end),('after2018','2018-12-28',end),('after2021','2021-12-31',end),('through2025',start,'2025-12-31'),('no2026late',cut,'2025-12-31')]:
        rows.append(results(name,first=a,last=b))
    for f in ['515080','515180','index']:
        cols=['159915',f] if f!='index' else ['CYTR','HLTR']
        r=data[cols].loc[cut:].reindex(days)
        sn={k:v.copy() for k,v in main.items()}
        for a in sn.values():a[days<pd.Timestamp(cut)]=np.nan
        rows.append(results('fund_'+f,sig=sn,returns=r,first=cut))
    rho=pd.concat(rows)
    rho.to_csv(root/'stress.csv',float_format='%.8f')
    return rho
def intervals():
    t=alloc({k:main[k] for k in focus})
    df=pd.DataFrame({k:v.nav for k,v in t.items()})
    rng=np.random.default_rng(92814)
    out=[]; rolled=[]
    for tag,begin in [('all',start),('late',cut)]:
        rt=np.log(df.reindex(mi).loc[begin:]).diff().dropna()
        for block in [6,12,24]:
            n=len(rt)
            ix=(rng.integers(n,size=(15000,int(np.ceil(n/block))))[:,:,None]+np.arange(block)).reshape(15000,-1)[:,:n]%n
            for k,ref in [('smooth_full','base_full'),('smooth_vol','base_full'),('base_vol','base_full'),('smooth_vol','base_vol')]:
                delta=rt[k]-rt[ref]
                d=delta.to_numpy()[ix].mean(axis=1)*12
                out.append({'stage':tag,'rule':k,'reference':ref,'block':block,'estimate':delta.mean()*12,'p025':np.quantile(d,.025),'p975':np.quantile(d,.975)})
        for j in [12,36,60]:
            for k,ref in [('smooth_full','base_full'),('smooth_vol','base_full'),('smooth_vol','base_vol')]:
                z=((rt[k]-rt[ref]).rolling(j).sum()).dropna()
                rolled.append({'stage':tag,'rule':k,'reference':ref,'months':j,'count':len(z),'won':(z>0).sum(),'winRate':(z>0).mean(),'worstLog':z.min(),'worstEnd':z.idxmin()})
    i=pd.DataFrame(out);i.to_csv(root/'paired.csv',index=False,float_format='%.8f')
    r=pd.DataFrame(rolled);r.to_csv(root/'rolling.csv',index=False,float_format='%.8f')
    print(i.query('block==12').round(5).to_string(index=False));print(r.query("stage=='all'").round(4).to_string(index=False))
def records():
    d=breadth.copy()
    d=d[['cyN','cyAbove','cy200','hlN','hlAbove','hl200']]
    d['R']=ratio.loc[d.index]
    d['inverse']=total.pct_change().rolling(120).std().pipe(lambda z:z.HLTR/(z.CYTR+z.HLTR))
    d['base']=(d.inverse+np.where(d.R<.35,.2,np.where(d.R>.70,-.2,0))).clip(0,1)
    d['spread']=d.cy200-d.hl200
    d['spread3']=d.spread.rolling(3).mean()
    d['shift']=(d.spread3*.5).clip(-.15,.15).fillna(0)
    d['w']=(d.base+d['shift']).clip(0,1)
    d['vol60']=[(total.pct_change().loc[:dt].tail(60).values@np.array([w,1-w])).std(ddof=1)*np.sqrt(242) for dt,w in d.w.items()]
    d['stock']=(.18/d.vol60).clip(0,1)
    d['cy_weight']=d.w*d.stock
    d['hl_weight']=(1-d.w)*d.stock
    d['cash']=1-d.stock
    d['execution']=days.to_series().shift(-1).reindex(d.index)
    d['status']='closed';d.loc[d.index[-1],'status']='indicative'
    np.testing.assert_allclose(d[['cy_weight','hl_weight']].values[:-1],main['smooth_vol'][me[mi>=pd.Timestamp(start)]])
    d.to_csv(root/'targets.csv',float_format='%.9f')
    print('targets',d.tail(5).round(4).to_string())
    print('2015',d.loc['2015-04':'2015-12',['R','cy200','hl200','stock','vol60']].round(4))
    print('summary',d.iloc[:-1].stock.describe(),(d.iloc[:-1].stock<1).sum())
if __name__=='__main__':
    checks();records()
    print(unit_controls().query("part!='early'")[['part','ann','mdd','equity','eqtarget']].round(4).to_string())
    f=robustness()
    print(f.reset_index().query('not test.str.endswith("-late")',engine='python').pivot(index='test',columns='rule',values=['ann','mdd']).round(4).to_string())
    intervals()
