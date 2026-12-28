"""红利仓股债择时。输入冻结的外层目标与历史行情，复算每日持仓与净值。"""
from pathlib import Path
import os
import numpy as np
import pandas as pd
os.chdir(Path(__file__).resolve().parent)
def read(name):return pd.read_csv('inputs/'+name+'.csv',index_col='Date',parse_dates=['Date'])
def save(x,f):x.to_csv(f+'.csv',encoding='utf-8-sig',float_format='%.10f')
q=read('series'); days=q.index
target=read('targets').dropna(subset=['execution'])
target.index=pd.to_datetime(target.execution)
tr=read('bond_index').H11077
b=read('b').close.reindex(days).ffill()
listing=pd.Timestamp('2017-08-24')
hybrid=pd.concat([tr,b.loc[listing:].iloc[1:]*tr.iloc[-1]/b[listing]])
prices=pd.concat([q.CYTR,q.HLTR,read('px').tr,hybrid.rename('bond')],axis=1)
px=read('qfq')
flow=read('signals_daily')
ref={'live':read('live_daily'),'long':read('index_daily')}
split=pd.Timestamp('2022-01-28')
start=days.get_loc(pd.Timestamp('2013-02-20'))
blocked=days.get_loc(pd.Timestamp('2018-08-17'))
def indicators(nd=250,nr=14,rounding=True):
    c=px.qfq_close.round(3) if rounding else px.qfq_close
    o=px.qfq_open.round(3) if rounding else px.qfq_open
    ma=c.rolling(nd).mean()
    ch=c.diff().fillna(0)
    r=100*ch.clip(lower=0).ewm(alpha=1/nr).mean()/ch.abs().ewm(alpha=1/nr).mean()
    x=100*(c/ma-1)
    return dict(c=c.values,o=o.values,x=x.values,r=r.values,z=flow.z.values,
                trend=((ma>ma.shift(10))&(c>c.rolling(10).mean())).values)
I=indicators()
def signal(entry='123',exit='1234',wait=12,filter=False,info=I,lo=-2.5,hi=6,trail=2.5,hot=75,top=4,upper=5,lower=1,cold=30):
    # 只利用当天或更早收盘资料决定下一交易日状态。参考成本仅在持有后用于 S4。
    c,o,x,r,z,tr=(info[k] for k in ['c','o','x','r','z','trend'])
    f=np.zeros(len(days),np.int8)
    last=-9999
    for i in range(start,len(days)-1):
        u,v=x[i],r[i]
        f[i+1]=f[i]
        if i+1==blocked: continue
        if f[i]:
            peak=max(peak,u)
            sell=('1' in exit and u>=16 or '2' in exit and u>=top and v>=hot or
                  '3' in exit and peak>=hi and u<peak-trail or
                  '4' in exit and c[i]>=1.045*cost and v<67.5<=r[i-1] or
                  'R' in exit and v>=hot or 'H' in exit and u>=hi or 'T' in exit and u<0 or
                  'P' in exit and u>=0)
            if sell: f[i+1]=0;last=i+1
        elif i-last>=wait:
            buy=('1' in entry and u<lo or
                  (not filter or z[i]>=0) and ('2' in entry and u<lower and v<cold or
                  '3' in entry and 0<=u<=upper and tr[i]) or
                  'R' in entry and v<cold or 'L' in entry and u<lower or 'T' in entry and u>0 or
                  'A' in entry)
            if buy:f[i+1]=1;peak=u;cost=o[i+1]
    return f
def run(flags,span='live',fee=.001,lag=0,details=False):
    """列并行。先按原持仓计当日盈亏，再在收盘调仓，股票和债券每一边收费。"""
    dt=ref[span].index
    t=target.loc[:dt[0]].iloc[-1]
    init=np.array([t.cy_weight,t.hl_weight,0,0,t.cash])
    init[:2]*=prices.loc[dt[0]].values[:2]/prices.loc[t.name].values[:2]
    init/=init.sum()
    cp=prices.loc[dt]
    assert cp.notna().all().all()
    growth=cp.pct_change().fillna(0).to_numpy()+1
    monthly=target[['cy_weight','hl_weight']].reindex(dt).to_numpy()
    fg=flags.shift(lag).loc[dt].to_numpy(dtype=bool)
    n=fg.shape[1]
    x=np.repeat(init[:,None],n,axis=1)
    nav=np.ones(fg.shape)
    if details:
        detail=np.zeros((len(dt),6,n))
        detail[0,:5]=x
    for j in range(1,len(dt)):
        d=dt[j]
        x[:4]*=growth[j,:,None]
        a,h=monthly[j]
        trade=0.
        s=fg[j].copy()
        if d==pd.Timestamp('2018-08-17'):s=fg[j-1].copy()
        if np.isfinite(a):
            y=np.zeros_like(x)
            y[0]=a;y[2]=h*s;y[3]=h*(~s);y[4]=max(0,1-a-h)
            tot=x.sum(axis=0)
            trade=np.abs(y[:4]-x[:4]/tot).sum(axis=0)
            x=y*tot*(1-fee*trade)
        else:
            rotate=(s&(x[3]>0))|(~s&(x[2]>0))
            if rotate.any():
                val=x[2]+x[3]
                new=val*(1-fee)/(1+fee)
                trade=np.where(rotate,(val+new)/x.sum(axis=0),0)
                val=np.where(rotate,new,val)
                x[2]=s*val;x[3]=(~s)*val
        if d==listing:
            # 早期国债代理切换至 ETF，若同时换仓则已计费
            both=(~fg[j-1])&(~s)
            amount=x[3]*(1-fee)/(1+fee)
            trade=trade+np.where(both,(x[3]+amount)/x.sum(axis=0),0)
            x[3]=np.where(both,amount,x[3])
        nav[j]=x.sum(axis=0)
        if details:
            detail[j,:5]=x/nav[j]
            detail[j,5]=trade
    v=pd.DataFrame(nav,index=dt,columns=flags.columns)
    if details:return v,detail
    return v
def stats(v):
    years=(v.index[-1]-v.index[0]).days/365.25
    a=v.iloc[-1]/v.iloc[0]
    dd=v/v.cummax()-1
    return pd.DataFrame({'CAGR':a**(1/years)-1,'MDD':dd.min(),'low':dd.idxmin(),'final':a,'vol':v.pct_change().std()*np.sqrt(242)})
# 独立参数数目，分别计算 MA250、RSI14、两个10日窗、20/252日窗，每个有数值的阈值及冷静期。
def count(entry='123',exit='1234',wait=12,filter=False,**kw):
    return (int(any(a in entry for a in '123LT') or any(a in exit for a in '123TPH'))+
            int('2' in entry or 'R' in entry or any(a in exit for a in '24R'))+
            int(wait>0)+3*int(filter and ('2' in entry or '3' in entry))+
            sum({'1':1,'2':2,'3':4,'R':1,'T':0,'L':1,'A':0}[b] for b in entry)+
            sum({'1':1,'2':2,'3':2,'4':2,'R':1,'H':1,'P':0,'T':0}[b] for b in exit))
def rules():
    groups={}
    def add(code,name,e,s,w=12,z=False,**kw):
        groups[code]=(name,dict(entry=e,exit=s,wait=w,filter=z,**kw))
    add('M','原主方案','123','1234',12,True)
    add('F','仅去份额','123','1234')
    add('A','三买两卖','123','23')
    add('B','回调或趋势＋两卖','13','23')
    add('C','深跌或超卖＋两卖','12','23')
    add('D','仅深跌＋两卖','1','23')
    add('E','回调或趋势＋跟踪退出','13','3')
    add('G','低位或趋势＋两卖','L3','23')
    add('H','低位＋两卖','L','23')
    add('J','低位＋跟踪退出','L','3')
    add('K','低位＋跟踪退出，无等待','L','3',0)
    add('L','低位＋高位','L','H',0)
    add('N','深跌＋高位','1','H',0)
    add('P','深跌＋回均线','1','P',0)
    add('R','RSI 双阈值','R','R',0,hot=70)
    add('T','站上年线','T','T',0)
    add('U','回调或趋势＋两卖，无等待','13','23',0)
    add('V','深跌或趋势＋两卖及份额','13','23',12,True)
    add('W','三买两卖及份额','123','23',12,True)
    add('X','低位＋RSI 或跟踪退出','L','R3')
    add('Y','深跌或趋势＋RSI 或跟踪退出','13','R3')
    add('Z','三买＋跟踪退出','123','3')
    add('S5','五参数·到线退出','1R','H',0)
    add('S6','六参数·回落退出','1R','3',0,trail=2)
    add('S7','七参数·限制低位','12','3',0,trail=2)
    add('S15','保留份额·两卖','123','R3',0,True)
    add('S9','九参数·盈利转弱','L3','4',0)
    add('S4','双阈值加等待','L','H')
    return groups
def parts(vl,vs):
    return dict(live=vs,long=vl,early=vl.loc[:split],late=vs.loc[split:])
def summarize(fs):
    vs=run(fs);vl=run(fs,'long')
    out=pd.concat({k:stats(v)[['CAGR','MDD']].add_prefix(k+'_') for k,v in parts(vl,vs).items()},axis=1)
    out.columns=out.columns.droplevel(0)
    for span in parts(vl,vs):
        out[span+'_pass']=(out[span+'_CAGR']>=out.loc['M',span+'_CAGR']-.01)&(out[span+'_MDD']>=out.loc['M',span+'_MDD']-.02)
    return out,vs,vl
if __name__=='__main__':
    g=rules()
    f=pd.DataFrame({k:signal(**arg) for k,(name,arg) in g.items()},index=days)
    assert (f.M==flow.held).all()
    out,vs,vl=summarize(f)
    for k,v in [('live',vs),('long',vl)]:
        np.testing.assert_allclose(v.M,ref[k].nav,atol=2e-7)
        save(v,'nav_'+k)
    save(f,'states')
    out.insert(0,'n',[count(**k) for _,k in g.values()])
    out.insert(1,'name',[n for n,_ in g.values()])
    print(out.drop(columns='name').round(4).to_string())
    save(out,'comparison')
