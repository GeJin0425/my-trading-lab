"""按每日收盘全收益计算，先按原权重计入当日涨跌，再执行上一交易日的指令。"""
from pathlib import Path
import numpy as np
import pandas as pd
root = Path(__file__).resolve().parent
data = pd.read_csv(root/'series.csv', parse_dates=['Date'],index_col='Date')
days = data.index
ratio = data.CY / data.HL
total = data[['CYTR','HLTR']]
relative = data.CYTR / data.HLTR
me = np.flatnonzero(days[:-1].month != days[1:].month)
mi = days[me]
months = total.loc[mi]
def targets(x, y=None):
    a=np.broadcast_to(x,(len(days),))
    b=1-a if y is None else np.broadcast_to(y,a.shape)
    return np.column_stack((a,b))
def month(x,y=None):
    a=targets(np.nan)
    x=np.broadcast_to(x,(len(me),))
    a[me]=np.column_stack((x,1-x if y is None else np.broadcast_to(y,x.shape)))
    return a
def threshold(lo=.35,hi=.70,freq='D',middle='hold',size=.5):
    r=ratio if freq=='D' else ratio.loc[mi]
    w=np.where(r<lo,.5+size,np.where(r>hi,.5-size, np.nan if middle=='hold' else .5))
    if freq=='D' and middle=='balanced':
        w=np.where(w==np.roll(w,1),np.nan,w)
        w[0]=np.nan
    return targets(w) if freq=='D' else month(w)
def mom(k=6,size=.2):
    r=relative.loc[mi].pct_change(k)
    return month(.5+size*np.sign(r))
def ma(k=10):
    avg=months.rolling(k).mean()
    valid=(months>avg).astype(float).where(avg.notna())*.5
    return month(valid.CYTR,valid.HLTR)
def rev(k=36,p=.2):
    rank=relative.loc[mi].rolling(k).rank(pct=True)
    w=np.where(rank<=p,.7,np.where(rank>1-p,.3,.5))
    return month(np.where(rank.isna(),np.nan,w))
def risk(k=120):
    vol=total.pct_change().rolling(k).std()
    return month((vol.HLTR/(vol.CYTR+vol.HLTR)).loc[mi])
def fixed(w):
    return month(w)
def confirm(lo=.35,hi=.70,k=3,size=.2):
    # 月底处于极值区，且过去k个月相对表现已转向，才偏配
    r=ratio.loc[mi]
    ch=relative.loc[mi].pct_change(k)
    return month(np.where((r<lo)&(ch>0),.5+size,np.where((r>hi)&(ch<0),.5-size,.5)))
def run(signal,initial=(.5,.5),returns=total,fee=.001,lag=1):
    rets=returns.pct_change(fill_method=None).fillna(0).to_numpy()+1
    n=len(days)
    port=np.empty((n,2))
    nav=np.empty(n)
    trades=np.zeros(n)
    nav[0]=1.
    port[0]=initial
    assert lag>=1
    # 净值法。权重随市场漂移，现金零收益，首笔与期末不计买入和清算费用
    for i in range(1,n):
        old=port[i-1]
        new=old*rets[i]
        gross=1.+(new[0]-old[0])+(new[1]-old[1])
        new/=gross
        if i>=lag and not np.isnan(signal[i-lag,0]):
            t=signal[i-lag]
            trd=abs(t[0]-new[0])+abs(t[1]-new[1])
            if trd>1e-10: trades[i]=trd
            new=t
        nav[i]=nav[i-1]*gross*(1.-fee*trades[i])
        port[i]=new
    return pd.DataFrame({'nav':nav,'cy':port[:,0],'hl':port[:,1],'trade':trades},index=days)
def combo(lo=.35,hi=.7,size=.2,k=120):
    base=risk(k)[me,0]
    off=threshold(lo,hi,'M','balanced',size)[me,0]-.5
    return month((base+off).clip(0,1))
def budget(scale=.60):
    return combo()*scale
def models():
    stable=targets(np.nan)
    return {'CY':(stable,(1,0)),'HL':(stable,(0,1)),'BH':(stable,), '50':(month(.5),),
    'Hold':(threshold(),), 'MHold':(threshold(freq='M'),),
    'DFlat':(threshold(middle='balanced'),), 'Flat':(threshold(freq='M',middle='balanced'),),
    'Tilt':(threshold(freq='M',middle='balanced',size=.2),),
    'VolTilt':(combo(),),'VolTilt60':(budget(),(.3,.3)),
    'Mom':(mom(),),'Rev':(rev(),),'Confirm':(confirm(),),
    'InvVol':(risk(),),'35':(month(.35),(.35,.65)),'MA':(ma(),),'60equity':(month(.3,.3),(.3,.3))}
def metrics(s,first=None,last=None):
    df=s.loc[first:last]
    x=df.nav
    yr=(x.index[-1]-x.index[0]).days/365.25
    dd=x/x.cummax()-1
    return {'ann':(x.iloc[-1]/x.iloc[0])**(1/yr)-1,'mdd':dd.min(),'vol':x.pct_change().std()*np.sqrt(242),
            'growth':x.iloc[-1]/x.iloc[0],'cy':df.cy.mean(),'hl':df.hl.mean(),
            'chg':(df.trade.iloc[1:]>0).sum(),'turn':df.trade.iloc[1:].sum()/yr,
            'peak':x.loc[:dd.idxmin()].idxmax().strftime('%Y-%m-%d'),'trough':dd.idxmin().strftime('%Y-%m-%d')}
def table(results,first=None,last=None):
    return pd.DataFrame({k:metrics(v,first,last) for k,v in results.items()}).T
def dfannual(results):
    d=pd.DataFrame({k:v.nav for k,v in results.items()})
    v=d.resample('YE').last()
    return v/v.shift().fillna(1)-1
if __name__=='__main__':
    details={name:run(*pair) for name,pair in models().items()}
    records=[]
    for name,f,t in [('all',None,None),('to2019',None,'2019-12-31'),('from2020','2019-12-31',None),('to2025',None,'2025-12-31'),('2014_25','2013-12-31','2025-12-31')]:
        tbl=table(details,f,t)
        print(name,tbl.astype({k:float for k in tbl.columns[:8]}).round(4).to_string())
        records.append(tbl.assign(period=name))
    pd.concat(records).rename_axis('strategy').to_csv(root/'summary.csv',float_format='%.7f')
    dfannual(details).to_csv(root/'annual.csv',float_format='%.7f')
    print(dfannual(details).round(3).to_string())
    v=details['Hold']
    events=v[v.trade>0].copy()
    events['signal_date']=days.to_series().shift().loc[events.index]
    events['signal_ratio']=ratio.shift().loc[events.index]
    events.to_csv(root/'switches.csv',float_format='%.7f')
    ties=pd.DataFrame({'price_ratio':ratio.loc[mi],'vol_weight':risk()[me,0],'target_cyb':combo()[me,0],'execution':days[me+1]},index=mi)
    ties.to_csv(root/'month-end.csv',float_format='%.7f')
    for k in ['Hold','MHold']:
        d=details[k];print(k,d[d.trade>0].assign(signalratio=ratio.shift())[lambda q:q.cy.ne(q.cy.shift())].round(4).to_string())
    pd.concat({k:d[['nav','cy','hl','trade']] for k,d in details.items()},axis=1).to_csv(root/'daily.csv',float_format='%.7f')
