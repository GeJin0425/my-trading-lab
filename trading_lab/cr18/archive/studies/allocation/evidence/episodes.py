"""月末低比值后，按下一交易日收盘切换的相对收益。各列为小数，未扣交易成本。"""
from pathlib import Path
import numpy as np,pandas as pd
here=Path(__file__).resolve().parent
df=pd.read_csv(here.parent/'inputs/series.csv',index_col='Date',parse_dates=['Date'])[['CY','HL','CYTR','HLTR']]
assert df.index.is_unique and df.index.is_monotonic_increasing
m=df[df.index.to_period('M')!=df.index.to_series().shift(-1).dt.to_period('M')].iloc[:-1].copy()
m['R']=m.CY/m.HL
m['exec']=df.index.to_series().shift(-1).reindex(m.index)
m['exit']=m['exec'].shift(-1)
def detail(i,j):
    d=df.loc[i:j]
    f=d.iloc[-1]/d.iloc[0]
    log=np.log(f.CYTR/f.HLTR)
    return dict(cy=f.CY-1,hl=f.HL-1,price_gap=f.CY-f.HL,cytr=f.CYTR-1,hltr=f.HLTR-1,
                gap=f.CYTR-f.HLTR,log_gap=log,relative=np.expm1(log),
                cy_drawdown=(d.CYTR/d.CYTR.cummax()-1).min(),hl_drawdown=(d.HLTR/d.HLTR.cummax()-1).min(),
                minrel=((d.CYTR/d.HLTR)/(d.CYTR/d.HLTR).iloc[0]-1).min())
def runs(mm,threshold=.35):
    under=mm.R<threshold
    data=[]
    for k,v in mm[under].groupby((~under).cumsum()):
        start=v.iloc[0]['exec'];end=v.iloc[-1]['exit']
        if pd.isna(end):continue
        data.append(dict(signal=v.index.min(),last=v.index.max(),months=len(v),start=start,end=end,
                         R=v.R.iloc[0],R_low=v.R.min(),**detail(start,end)))
    return pd.DataFrame(data)
def monthdata(base):
    obs=[]
    for row in base.dropna().itertuples():
        obs.append(dict(signal=row.Index,R=row.R,start=row.exec,end=row.exit,**detail(row.exec,row.exit)))
    return pd.DataFrame(obs)
def summary(x,discount=0.0):
    return pd.Series(dict(periods=len(x),wins=int((x.gap>0).sum()),positive=int((x.cytr>0).sum()),
            median=x.gap.median(),mean=x.gap.mean(),log_gap=x.log_gap.sum(),
            relative=np.expm1(x.log_gap.sum()),relative_price=np.prod((1+x.cy)/(1+x.hl))-1,
            cum_cytr=np.prod(1+x.cytr)-1,cum_hltr=np.prod(1+x.hltr)-1,
            flips=((x.gap>0)!=(x.price_gap>0)).sum()))
if __name__=='__main__':
    print('all months before 2012',m.head(20).R)
    for start in ['2010-06','2011-12','2013-02','2017-08']:
        y=m.loc[start:]; x=runs(y); mo=monthdata(y); lows=mo.query('R<0.35')
        print('START',start)
        if start in ['2010-06','2011-12']:print(x.round(5).to_string(index=False))
        print(pd.DataFrame({'all':summary(x),'no24episode':summary(x[~((x.start<'2024-10-01')&(x.end>'2024-09-23'))]),'month':summary(lows),'noSep24':summary(lows[lows.signal!='2024-08-30'])}).round(5).T.to_string())
        if start=='2011-12':
            print('Low monthly data',lows[['signal','start','end','R','cytr','hltr','gap','price_gap','log_gap']].round(5).to_string(index=False))
            lows.to_csv(here/'low_months.csv',index=False)
        x.to_csv(here/f'runs_{start}.csv',index=False)
