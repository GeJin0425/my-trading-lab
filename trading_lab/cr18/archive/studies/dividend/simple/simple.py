"""模拟上证红利ETF 510880 的少参数择时。只读取 px.csv 和可选的 site.json。
随 dividend 组在独立运行目录复算。
"""
from pathlib import Path
import json
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parent
PX=ROOT.parent/'prices/px.csv'
SITE=ROOT.parent/'site.json'
p=pd.read_csv(PX,parse_dates=['Date'],index_col='Date')
assert p.index.is_unique and p.index.is_monotonic_increasing and p.min().min()>0
dates=p.index
start=pd.Timestamp('2011-12-30'); cut=pd.Timestamp('2022-01-28'); end=pd.Timestamp('2026-12-25')
assert dates[-1]==end and all(t in dates for t in [start,cut])
# 已有含息收益路径 tr，反推每份现金分红并核对。除息日卖出者享有该笔分红，开盘买入者不享有。
cash=((p.tr/p.tr.shift())*p.raw.shift()-p.raw).fillna(0).round(7)
assert cash.min()>=0 and np.allclose((p.raw+cash)/p.raw.shift(),p.tr/p.tr.shift(),equal_nan=True,atol=1e-9,rtol=0)
# 构造正向链接的复权收盘价序列。各日与当时按除息参考价格复权的历史数据计算信号等价。
adj=((p.raw.shift()-cash)/p.raw.shift()).fillna(1.)
signal_price=p.raw/adj.cumprod()
assert np.allclose(p['open']/p.raw,p.tr_open/p.tr)
labels={'hold':'买入持有','revert':'低1.67%买入，回均线卖出','band':'低1.67%买入，高5%卖出','symmetric':'低5%买入，高5%卖出',
        'trend':'高于均线持有','trend_band':'高5%买入，低1.67%卖出','site_dates':'网站公布的交易时点，闲时现金'}
def signals(price=signal_price):
    ma=price.rolling(250,min_periods=250).mean()
    bias=price/ma-1
    assert bias.loc[start:].notna().all()
    data=pd.DataFrame({'hold':1.,'trend':(bias>0).astype(float)},index=dates)
    # 1 买入，0 卖出，空值延续既有仓位
    for key,lo,hi in [('revert',-.0167,0.),('band',-.0167,.05),('symmetric',-.05,.05)]:
        data[key]=np.where(bias<=lo,1.,np.where(bias>=hi,0.,np.nan))
    data['trend_band']=1.-data.band
    if SITE.exists():
        source=json.loads(SITE.read_text())
        s=source['series']
        assert s['dates'][0]==str(cut.date())
        hist=price.loc[cut:]*p.raw.iloc[-1]/price.iloc[-1]
        if price is signal_price:
            assert (hist.round(3)==np.asarray(s['close'])).all()
        data['site_dates']=np.nan
        for trade in source['trades']:
            for col,side in [('buy',1.),('sell',0.)]:
                t=pd.Timestamp(trade[col+'_signal_date'])
                assert dates[dates.get_loc(t)+1]==pd.Timestamp(trade[col+'_date'])
                data.at[t,'site_dates']=side
    return data[[k for k in labels if k in data]],bias
def run(sig,base,fee=.001):
    # 基准日收盘为现金 1，次交易日开盘执行基准日信号。除息日继续持有时以收盘价再投资。
    pos=sig.loc[base:].ffill().fillna(0.).shift(1,fill_value=0.)
    old=pos.shift(1,fill_value=0.)
    trade=pos-old
    factor=(p.tr/p.tr.shift()).reindex(pos.index).where(old.eq(1.),1.)
    factor=factor.mask(trade>0,(p.raw/p['open'])*(1-fee))
    factor=factor.mask(trade<0,(p['open']*(1-fee)+cash)/p.raw.shift())
    assert factor.notna().all() and (factor>0).all()
    return pd.DataFrame({'nav':factor.cumprod(),'held':pos,'order':trade})
def stat(key,x,a,b,period,mode):
    z=x.loc[a:b]
    ret=z.nav.iloc[-1]/z.nav.iloc[0]
    years=(b-a).days/365.25
    dd=z.nav/z.nav.cummax()-1
    peak=z.loc[:dd.idxmin()].nav.idxmax()
    buy=z.order.iloc[1:]>0;sell=z.order.iloc[1:]<0
    return dict(period=period,mode=mode,rule=key,name=labels[key],start=a,end=b,ann=ret**(1/years)-1,cumulative=ret-1,mdd=dd.min(),peak=peak,trough=dd.idxmin(),
                vol=z.nav.pct_change().std()*np.sqrt(242),exposure=z.held.iloc[1:].mean(),buys=int(buy.sum()),sells=int(sell.sum()),
                start_pos=z.held.iloc[0],end_pos=z.held.iloc[-1])
def test(price=signal_price,fee=.001,save=False):
    sig,bias=signals(price)
    ret=[]; series=[]; trades=[]; completed=[]
    for key in sig:
        path=run(sig[key],start,fee)
        if key!='site_dates':
            ret.append(stat(key,path,start,cut,'early','carry'))
            ret.append(stat(key,path,start,end,'all','carry'))
        ret.append(stat(key,path,cut,end,'recent','carry'))
        clean=run(sig[key],cut,fee)
        ret.append(stat(key,clean,cut,end,'recent','reset'))
        if key=='hold':
            assert np.isclose(path.nav.iloc[-1],(1-fee)*p.tr.iloc[-1]/p.tr_open.loc[path.index[1]])
        if save:
            for z,tag in [(path,'carry'),(clean,'reset')]:
                sub=z.copy()
                if key=='site_dates':sub=sub.loc[cut:]
                sub['rule']=key;sub['mode']=tag;series.append(sub)
                enter=None
                for i,v in sub[sub.order!=0].iterrows():
                    if v.order==1:
                        enter=i
                        principal=sub.at[dates[dates.get_loc(i)-1],'nav']
                    if v.order==-1:
                        assert enter is not None
                        segment=pd.concat([pd.Series([principal]),sub.loc[enter:i,'nav']],ignore_index=True)
                        completed.append([key,tag,enter,i,(i-enter).days,v.nav/principal-1,(segment/segment.cummax()-1).min(),segment.min()/principal-1])
                        enter=None
                    day=dates[dates.get_loc(i)-1]
                    trades.append([key,tag,day,i,bias.loc[day],p.at[i,'open'],int(v.order),v.nav])
    if save:
        pd.DataFrame(completed,columns=['rule','mode','entry','exit','calendar_days','gain','mdd','worst_vs_entry']).to_csv(ROOT/'round_trips.csv',index=False,float_format='%.10f')
        pd.concat(series).to_csv(ROOT/'paths.csv',float_format='%.10f')
        pd.DataFrame(trades,columns=['rule','mode','signal_date','execution','signal_bias','open','order','nav']).to_csv(ROOT/'trades.csv',index=False,float_format='%.10f')
    return pd.DataFrame(ret)
if __name__=='__main__':
    df=test(save=True)
    df.to_csv(ROOT/'summary.csv',float_format='%.10f',index=False)
    print(df[['period','mode','rule','ann','cumulative','mdd','vol','exposure','buys','sells','start_pos','end_pos']].sort_values(['mode','period']).round(5).to_string(index=False))
    s=pd.concat([test(price=p.tr).assign(alternative='tr_signal'),test(fee=.003).assign(alternative='30bp')])
    s.to_csv(ROOT/'sensitivity.csv',index=False,float_format='%.10f')
