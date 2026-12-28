"""510880 生产参数的价格信号反查。无需网站代码。运行 python early.py。
四种出场全部保留，比较撤除份额过滤和仅用深度偏离入场。"""
from pathlib import Path
import numpy as np
import pandas as pd

home=Path(__file__).resolve().parent
data=home.parent/'prices'
def read_csv(f):return pd.read_csv(data/f,index_col='Date',parse_dates=['Date'])
px=read_csv('px.csv'); q=read_csv('qfq.csv')
days=px.index
assert q.index.equals(days) and days.is_monotonic_increasing and days.is_unique
assert np.allclose(px.raw,q.raw) and np.allclose(px.open,q.open)
assert np.allclose(px.tr.to_numpy()[1:]/px.tr.to_numpy()[:-1],((px.raw+q.cash)/px.raw.shift()).iloc[1:])
a=days.get_loc('2011-12-30'); b=days.get_loc('2022-01-28'); n=len(days); end=n-1
assert days[end]==pd.Timestamp('2026-12-25')
def sma(prices,k):
    return np.append(np.full(k-1,np.nan),np.convolve(prices,np.ones(k)/k,'valid'))
def indicators(rounding=None):
    c=q.qfq_close.to_numpy(); o=q.qfq_open.to_numpy()
    if rounding is not None:c=c.round(rounding);o=o.round(rounding)
    avg=sma(c,250)
    dev=100*(c/avg-1)
    slope=np.r_[np.zeros(10,dtype=bool),avg[10:]>avg[:-10]]
    # RSI14 写成正向变动的指数加权和占绝对变动的指数加权和，调节因子抵消。
    gain=movement=0.;momentum=np.full(n,np.nan)
    for i in range(1,n):
        d=c[i]-c[i-1]
        gain=13*gain/14+max(d,0.)
        movement=13*movement/14+abs(d)
        if i>=13 and movement: momentum[i]=100*gain/movement
    entry=np.select([dev < -2.50,(dev<1)&(momentum<30),(dev>=0)&(dev<=5)&slope&(c>sma(c,10))],[1,2,3],0)
    return c,o,dev,momentum,entry

def path(start,b1_only=False,rounding=None,fee=.001):
    # 从可能入场日期跳至第一个满足出场条件的收盘日，卖出次日起以空仓状态等待。
    c,o,dev,rsi,level=indicators(rounding)
    allowed=level==1 if b1_only else level>0
    eligible=np.flatnonzero(allowed)
    usage=np.zeros(n,dtype=int); logs=[]; i=start
    while i<end:
        j=np.searchsorted(eligible,i)
        if j>=len(eligible) or eligible[j]>=end:break
        signal=eligible[j]; buy=signal+1
        high=np.maximum.accumulate(dev[signal:])[1:]
        sell_flags=[
            dev[buy:]>=16,
            (dev[buy:]>=4)&(rsi[buy:]>=75),
            (high>=6)&(dev[buy:]<high-2.5),
            (c[buy:]/o[buy]>=1.045)&(rsi[buy:]<67.5)&(rsi[buy-1:-1]>=67.5),
        ]
        causes=np.select(sell_flags,[1,2,3,4],0)
        hits=np.flatnonzero(causes)
        sell=min(n,buy+int(hits[0])+1) if len(hits) else n
        usage[buy:sell]=1
        logs.append((signal,buy,sell,level[signal],int(causes[hits[0]]) if sell<n else 0))
        # 卖出成交日后第12个交易日收盘可再发信号，下一交易日开盘才能买。
        i=sell+12
    old=np.r_[0,usage[:-1]]; action=usage-old
    gross=np.ones(n)
    keep=(usage==1)&(old==1); buy=action==1; sell=action==-1
    gross[keep]=(px.tr/px.tr.shift()).to_numpy()[keep]
    gross[buy]=(1-fee)*(px.raw/px.open).to_numpy()[buy]
    gross[sell]=(((1-fee)*px.open+q.cash)/px.raw.shift()).to_numpy()[sell]
    wealth=gross.cumprod()
    assert np.isfinite(wealth).all() and (wealth>0).all() and wealth[start]==1.
    events=[]
    for g,s,t,level,cause in logs:
        trade=wealth[s:t]/wealth[s-1]-1
        events.append(dict(buy_type='B'+str(level),buy_signal=days[g],buy_date=days[s],
                           sell_type='S'+str(cause) if t<n else 'open',sell_signal=days[t-1] if t<n else pd.NaT,
                           sell_date=days[t] if t<n else pd.NaT,entry_dev=dev[g],entry_rsi=rsi[g],
                           gain=wealth[min(t,end)]/wealth[s-1]-1,floating_loss=min(0.,trade.min()),
                           worst_mark=days[s+trade.argmin()] if trade.min()<0 else pd.NaT,
                           held_sessions=t-s,held_days=(days[min(t,end)]-days[s]).days,
                           max_drawdown=(wealth[s:t]/np.maximum.accumulate(wealth[s:t])-1).min()))
    return pd.DataFrame(dict(nav=wealth,held=usage,order=action),index=days).iloc[start:],pd.DataFrame(events)

def stats(p,logs,f,l):
    z=p.loc[days[f]:days[l]]
    nav=z.nav
    years=(days[l]-days[f]).days/365.25
    dd=nav/nav.cummax()-1
    bought=logs[logs.buy_date.le(days[l])&(logs.sell_date.gt(days[f])|logs.sell_date.isna())]
    closed=bought[(bought.sell_date<=days[l])&(bought.buy_date>days[f])]
    worst=0.; sessions=0; calendar=0; lowest_date=None;entered=None
    for trade in bought.itertuples():
        first=max(f,days.get_loc(trade.buy_date))
        last=min(l+1,days.get_loc(trade.sell_date) if pd.notna(trade.sell_date) else n)
        pos=p.nav.loc[days[first]:days[last-1]]/p.nav.loc[:trade.buy_date].iloc[-2]-1
        if len(pos) and pos.min()<worst:worst=pos.min();lowest_date=pos.idxmin();entered=trade.buy_date
        sessions=max(sessions,last-first)
        calendar=max(calendar,(days[min(last,l)]-days[first]).days)
    return dict(start=days[f],end=days[l],growth=nav.iloc[-1]/nav.iloc[0],ann=(nav.iloc[-1]/nav.iloc[0])**(1/years)-1,
                mdd=dd.min(),peak=nav.loc[:dd.idxmin()].idxmax(),trough=dd.idxmin(),exposure=z.held.iloc[1:].mean(),
                buys=(z.order.iloc[1:]>0).sum(),sells=(z.order.iloc[1:]<0).sum(),wins=(closed.gain>0).sum(),pairs=len(closed),
                max_float_loss=worst,entry_for_loss=entered,worst_close=lowest_date,longest_sessions=sessions,longest_calendar=calendar,
                initial_pos=z.held.iloc[0],end_pos=z.held.iloc[-1])
if __name__=='__main__':
    summary=[]; details=[]; paths=[]
    for version,rounding,fee in [('primary',None,.001),('rounded3',3,.001),('fee30bp',None,.003)]:
        for rule in ['no_flow','only_B1']:
            for window,first in [('continuous',a),('fresh',b)]:
                p,log=path(first,rule=='only_B1',rounding,fee)
                if version in ['primary','rounded3']:
                    details.append(log.assign(rule=rule,window=window,variant=version))
                    paths.append(p.assign(rule=rule,window=window,variant=version))
                periods=[('early',a,b),('recent',b,end),('all',a,end)] if window=='continuous' else [('recent',b,end)]
                for label,f,l in periods:
                    summary.append(dict(variant=version,rule=rule,window=window,period=label,**stats(p,log,f,l)))
    pd.concat(paths).to_csv(home/'daily.csv',float_format='%.10f')
    pd.concat(details).to_csv(home/'trades.csv',index=False,float_format='%.10f')
    summary=pd.DataFrame(summary)
    summary.to_csv(home/'summary.csv',index=False,float_format='%.10f')
    print(summary[summary.variant=='primary'].round(5).to_string(index=False))
