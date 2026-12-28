"""离线复算，Python 3.10+，依赖 numpy、pandas。运行 python blend.py。"""
import numpy as np, pandas as pd, json
from pathlib import Path
import os
os.chdir(Path(__file__).parent)
OUT=Path("result")
OUT.mkdir(exist_ok=True)
def data(f):
    return pd.read_csv(f,index_col=0,parse_dates=[0])
raw=data("inputs/series.csv")
site=json.load(open('site.json'))
t=pd.DataFrame(site['trades'])
s=pd.DataFrame(site['series']).set_index('dates')
d=pd.to_datetime(s.index).rename("Date")
assert d.equals(raw.loc[d[0]:].index)
n=len(d)
import inputs.vol_check as vol
alltargets=vol.compute_targets()
y=raw.reindex(d)
px=data("prices/px.csv").reindex(d)
b=data("bond/b.csv").reindex(d)
ratio=raw.CY/raw.HL
benchmark=data('inputs/CSI300.csv').H00300.reindex(d)
def relative(a):
    z=np.array(a,dtype='float64')
    assert np.isfinite(z).all() and z.min()>0
    return z/z[0]
def factors(z):
    return np.vstack([np.ones(z.shape[1]),z[1:]/z[:-1]])
prices={'index':(y.CYTR,y.HLTR),'nav':(y['159915'],y['515180']),'nav80':(y['159915'],y['515080'])}
if Path('market/515180.csv').is_file() and Path('market/159915.csv').is_file():
    cy=data('market/159915.csv').reindex(d).tr
    for fn,mode in [('515180','market'),('515080','market80')]:
        if Path('market/'+fn+'.csv').is_file():
            prices[mode]=(cy,data('market/'+fn+'.csv').reindex(d).tr)
# 持仓顺序为创业板、中证红利、510880、511260、现金。各标的均已含分红。
rr={}
overnight=np.ones((n,5))
overnight[1:,2:4]=np.array([px.tr_open.values[1:]/px.tr.values[:-1],b.open.values[1:]/b.close.values[:-1]]).T
for m,(cy,hl) in prices.items():
    rr[m]=factors(np.stack([relative(j) for j in [cy,hl,px.tr,b.close,np.ones(n)]],axis=1))
# 开始日持有原有仓位，由1月初执行后的权重按市值漂移至1月28日；从下一月度调仓才引入新方案。
plans={}
for key,g in alltargets.groupby('rule'):
    g=g.dropna(subset=['execution']).set_index('execution')
    o=g.loc[:d[0]].iloc[-1]
    p0=np.array([o.cy_weight,o.hl_weight,0.,0.,o.cash])
    p0[:2]*=(raw.loc[d[0],['CYTR','HLTR']]/raw.loc[o.name,['CYTR','HLTR']]).to_numpy()
    plans[key]=p0/p0.sum(),{d.get_loc(j): (r.cy_weight,r.hl_weight) for j,r in g.loc[d[1]:].iterrows()}
def switches(delay=0,skip=(),only=(),late_flow=0):
    """按网站信号日的下一个交易日触发。可选附加延迟。"""
    action=np.zeros(n,int)
    for k,r in t.iterrows():
        assert d.get_loc(r.buy_signal_date)+1==d.get_loc(r.buy_date)
        assert d.get_loc(r.sell_signal_date)+1==d.get_loc(r.sell_date)
        assert abs(px.loc[r.buy_date,'open']-r.buy_price_raw)<1e-5
        assert abs(px.loc[r.sell_date,'open']-r.sell_price_raw)<1e-5
        if k+1 in skip or (only and r.buy_level not in only):continue
        entry=d.get_loc(r.buy_date)+delay+(late_flow if r.buy_level!='b1' else 0)
        exitday=d.get_loc(r.sell_date)+delay
        if entry<exitday:action[entry:exitday]=1
    return action
active=switches()
rr["same_assets"]=rr["index"].copy(); rr["same_assets"][:,2]=rr["index"][:,1]
def path(key="A",f=.25,kind='timed',when='close',fee=.001,flag=active,mode='index',cap=1.0):
    """
    月末上层权重次收盘执行。月中只切换子仓，不主动改变其它资产数量。
    主版收盘净额成交，开盘版本在同日遇到月调仓时限制新买入股票的当天减持。
    若改用中证红利做择时，额外记录固定底仓以便区分，按合计净额计费。
    """
    assert when in ('open','close','monthly')
    if kind=='same':assert when!='open'
    R=rr["same_assets"] if kind=="same" else rr[mode]
    x,plan=plans[key]
    x=x.copy()
    tape=np.zeros((n,8));tape[0,:5]=x
    prev=0
    is_on=False
    clashes=0
    for i in range(1,n):
        monthly=i in plan
        on=int(flag[i]) if when!='monthly' or monthly else prev
        flip=kind in ('timed','cash','same') and on!=prev and is_on
        op=when=='open' and flip
        off=4 if kind=='cash' else 3
        change=0
        if op:
            x*=overnight[i]
            old,new=(off,2) if on else (2,off)
            z=x[old] if old!=4 else 0.
            if old==4:z=parked
            amount=z*(1-fee*(old!=4))/(1+fee*(new!=4))
            change+=(z*(old!=4)+amount*(new!=4))/x.sum()
            x[old]-=z
            x[new]+=amount
            if new==4:parked=amount
            x*=R[i]/overnight[i]
        else:x*=R[i]
        if monthly:
            a,h=plan[i]
            tactical=min(max(0.,(h-a)/2) if f=="excess" else h*f,cap)
            share=on if kind in ('timed','same','cash') else {'stock':1.,'bond':0.,'fixed':.5,'fixed52':.52}[kind]
            ta=np.array([a,h-tactical,tactical*share,0.,max(0.,1.-a-h)])
            ta[off]+=tactical*(1-share)
            value=x.sum()
            # A股股票ETF买入当日不可卖出。若同日开盘新买入超出收盘目标，留至下次调仓，按比例缩小其余目标。
            if op and on and x[2]>0 and x[2]>value*ta[2]*(1-2*fee):
                fixed=x[2]
                other=value-fixed
                ta[2]=0.
                target=ta/ta.sum()*other
                target[2]=fixed
                diff=np.abs(target[:4]-x[:4]).sum()
                target[[0,1,3,4]]*=(1.-fee*diff/other)
                x=target
                clashes+=1
            else:
                if kind=='same':
                    # 构造虚拟子账户，在净交易成本上对同一中证红利品种合并。
                    delta=ta*value-x
                    diff=abs(delta[0])+abs(delta[1]+delta[2])+abs(delta[3])
                else:diff=np.abs(ta[:4]*value-x[:4]).sum()
                x=ta*(value-fee*diff)
            change+=diff/value
            parked=x.sum()*tactical*(1-share) if off==4 else 0.
            is_on=True
        elif flip and not op:
            old,new=(off,2) if on else (2,off)
            z=x[old] if old!=4 else parked
            amount=z*(1-fee*(old!=4))/(1+fee*(new!=4))
            change+=(z*(old!=4)+amount*(new!=4))/x.sum()
            x[old]-=z
            x[new]+=amount
            if new==4:parked=amount
        prev=on
        tape[i,:5]=x
        tape[i,5:]=[change,on,clashes]
    assert tape[:,:5].min()>-1e-9
    df=pd.DataFrame(tape,index=d,columns=['CY','CSIdiv','SHdiv','Bond','Cash','turn','signal','clashes'])
    df['nav']=tape[:,:5].sum(axis=1)
    df.iloc[:,:5]=tape[:,:5]/df.nav.to_numpy()[:,None]
    if kind=='same':
        df['CSIdiv']+=df.SHdiv
        df['SHdiv']=0.
    return df
def report(aset,lo=0,hi=None):
    a=aset.iloc[lo:hi]
    u=a.nav
    yrs=(u.index[-1]-u.index[0]).days/365.25
    draw=u/u.cummax()-1
    cagr=(u.iloc[-1]/u.iloc[0])**(1/yrs)-1
    risk=u.pct_change().std()*np.sqrt(242)
    return dict(start=u.index[0],end=u.index[-1],final=u.iloc[-1]/u.iloc[0],CAGR=cagr,MaxDD=draw.min(),
        vol=risk,Calmar=cagr/(-draw.min()) if draw.min()<0 else np.nan,
        peak=u.loc[:draw.idxmin()].idxmax(),trough=draw.idxmin(),
        avg_eq=a.iloc[:,:3].sum(axis=1).mean(),avg_bond=a.Bond.mean(),avg_turn=a.turn.iloc[1:].sum()/yrs,
        final_cy=a.CY.iloc[-1],final_hl=a.CSIdiv.iloc[-1],final_sh=a.SHdiv.iloc[-1],final_bond=a.Bond.iloc[-1],final_cash=a.Cash.iloc[-1],clashes=a.clashes.iloc[-1])
def main():
    ref=data("inputs/daily_nav.csv").smooth_vol.loc[d]
    ref=ref/ref.iloc[0]
    p0=path(f=0)
    np.testing.assert_allclose(p0.nav,ref,atol=1e-8)
    annual={}
    arr={}
    rows=[]
    def add(label,**kw):
        p=path(**kw)
        a=p.nav
        arr[label]=a
        rows.append(dict(name=label,**report(p)))
        if label in ['A_excess','A_0','A_25','A_50','A_100','B_25','A_25_open']:
            p.to_csv(OUT/('daily_'+label+'.csv'),float_format='%.10f')
        return p
    for k in sorted(plans):
        for z in [0,25,50,75,100]:add(f'{k}_{z}',key=k,f=z/100)
    for z in [25,50,100]:
        for kind in ['fixed','fixed52','bond','stock','same','cash']:
            add(f'A_{z}_{kind}',f=z/100,kind=kind)
        for when in ['open','monthly']:
            add(f'A_{z}_{when}',f=z/100,when=when)
        for lag in [1,2,5,10]:
            add(f'A_{z}_delay{lag}',flag=switches(delay=lag),f=z/100)
        add(f'A_{z}_flowdelay',flag=switches(late_flow=1),f=z/100)
        for j in range(1,17):
            add(f'A_{z}_skip{j}',flag=switches(skip=[j]),f=z/100)
        for subset in [('b1',),('b2',),('b3',),('b2','b3')]:
            add(f'A_{z}_only'+'+'.join(subset),flag=switches(only=subset),f=z/100)
        add(f'A_{z}_inverted',flag=1-active,f=z/100)
    add('A_excess',f='excess')
    for kind in ['fixed','stock','same','bond','cash']:add('A_excess_'+kind,f='excess',kind=kind)
    for when in ['open','monthly']:add('A_excess_'+when,f='excess',when=when)
    for mode in ['market','market80','nav']:add('A_excess_'+mode,f='excess',mode=mode)
    for skip in range(1,17):add('A_excess_skip'+str(skip),f='excess',flag=switches(skip=[skip]))
    for lag in [1,2,5,10]:add('A_excess_lag'+str(lag),f='excess',flag=switches(delay=lag))
    add('A_excess_bp30',f='excess',fee=.003)
    for cap in [.10,.15,.20,.25]:
        add(f'A_all_cap{int(cap*100)}',f=1,cap=cap)
    for z in [0,25,50,100]:
        for m in list(prices)[1:]: add(f'A_{z}_{m}',f=z/100,mode=m)
        for bp in [0,5,20,30,50]:add(f'A_{z}_bp{bp}',f=z/100,fee=bp/10000)
    df=pd.DataFrame(rows).set_index('name')
    bench={'CY':y.CYTR,'HL':y.HLTR,'HS300':benchmark,'SH':px.tr,'Gov':b.close}
    for lab,col in bench.items():
        a=pd.Series(relative(col),index=d)
        arr[lab]=a
        pp=p0.copy()
        pp['nav']=a
        pp.iloc[:,:6]=0.
        pp[['CY','CSIdiv','SHdiv','Bond'][{'CY':0,'HL':1,'SH':2,'Gov':3,'HS300':1}[lab]]]=1.
        rep=report(pp)
        if lab=='HS300':rep["final_hl"]=np.nan
        df.loc[lab]=rep
    df.to_csv(OUT/'tests.csv',float_format='%.10f')
    daily=pd.DataFrame(arr,index=d)
    daily.to_csv(OUT/'nav.csv',float_format='%.9f')
    annual=daily.iloc[[0]+list(np.flatnonzero(d.month!=np.roll(d.month,-1)))]
    annual.to_csv(OUT/'monthly_nav.csv',float_format='%.9f')
    annual=daily.loc[[d[0]]+list(daily.groupby(d.year).tail(1).index)].pct_change().iloc[1:].T
    annual.to_csv(OUT/'by_year.csv',float_format='%.9f')
    periods={}
    for sl in ['2022-01-28/2023-12-29','2023-12-29/2026-12-25','2022-01-28/2025-12-31','2022-01-28/2026-12-25','2026-09-21/2026-12-25']:
        a=daily.loc[slice(*sl.split('/'))]
        periods[sl]=pd.DataFrame({'total':a.iloc[-1]/a.iloc[0]-1,'CAGR':(a.iloc[-1]/a.iloc[0])**(365.25/(a.index[-1]-a.index[0]).days)-1,
            'MaxDD':(a/a.cummax()-1).min()})
    pd.concat(periods,names=['period','strategy']).to_csv(OUT/'periods.csv',float_format='%.9f')
    print(df.loc[['A_0','A_25','A_50','A_75','A_100','B_0','B_25','B_50','A_25_open','A_25_stock','A_25_bond','A_25_fixed','A_25_same','A_25_cash','A_25_delay1','A_25_delay5','A_25_skip10','A_25_monthly','A_25_inverted','A_25_bp30','A_0_bp30','CY','HL','HS300','SH','Gov'],['CAGR','MaxDD','vol','avg_eq','avg_turn','final_cy','final_hl','final_bond','clashes']].round(4).to_string())
    print(annual.loc[['A_0','A_25','A_50','A_100','A_25_fixed','A_25_bond','A_25_monthly','A_25_open']].round(4))
if __name__=='__main__':main()
