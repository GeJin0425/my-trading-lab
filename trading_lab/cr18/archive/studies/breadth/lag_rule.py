"""Period-by-period reconstruction of a proxy for the CSI Dividend basket.
Each report uses only its own disclosed holdings. Input: snapshot.csv, exported
from Eastmoney's yearly historical holdings for 090010, 161907.
"""
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parent
def select(raw):
    raw=raw.loc[raw.month.str.endswith(('06','12')) & raw.code.str.fullmatch(r'\d{6}')].copy()
    raw=raw.sort_values(['month','fund','rank','code']).drop_duplicates(['month','fund','code'],keep='first')
    raw['bp']=(raw.weight*100).round()
    g=raw.groupby(['month','code'],as_index=False).agg(name=('name','last'),mean_bp=('bp','mean'),fund_count=('fund','nunique'))
    g=g.sort_values(['month','fund_count','mean_bp','code'],ascending=[True,False,False,True])
    return g[g.mean_bp>=10].groupby('month').head(100)
def monthly(data,lag=4):
    rows=[]
    for month in pd.period_range(pd.Period('2011-08')+lag,'2019-11',freq='M'):
        seen=data.loc[data.month<=str(month-lag)]
        if not seen.empty:
            view=seen.loc[seen.month==seen.month.max(),['month','code','name']].copy()
            view['month']=str(month)
            rows.append(view)
    return pd.concat(rows,ignore_index=True)
if __name__=='__main__':
    raw=pd.read_csv(ROOT/'snapshot.csv',dtype={'code':str,'fund':str})
    data=select(raw)
    for lag in [0,4]:
        out=monthly(data,lag)
        out.to_csv(ROOT/f'members_auto_lag{lag}.csv',index=False)
