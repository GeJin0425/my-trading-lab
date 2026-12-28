"""每只股票一票。较早红利样本以延后四个月的持仓为主。"""
import pandas as pd,numpy as np
from pathlib import Path
root=Path(__file__).parent
def build():
    x=pd.read_csv(root/'stocks.csv',dtype={'code':str},parse_dates=['Date'])
    x['actual']=x.actual.eq(True)
    assert x.actual.sum()>0
    z=x.groupby(['Date','group','source']).size().rename('members').to_frame()
    for f in ['180','200','220','carry']:
        key='ma'+('200' if f=='carry' else f)
        ok=(x[key]>0)&((x.age<=60) if f=='carry' else x.actual)
        g=x[ok].assign(above=(x.close>x[key])[ok]).groupby(['Date','group','source']).above
        z['above'+f]=g.sum()
        z['valid'+f]=g.size()
        z['b'+f]=g.mean()
    z.to_csv(root/'coverage.csv',float_format='%.9f')
    w=z.reset_index()
    c=w.query("group=='CY'").set_index('Date')
    out=pd.DataFrame(index=c.index)
    for f in ['180','200','220','carry']:
        out['cy'+f]=c['b'+f]
        for source,k in [('lagged','hl'),('reconstructed','recon'),('reported','period')]:
            h=w.query("group=='HL' and source in ['515180',@source]").set_index('Date')
            out[k+f]=h['b'+f]
    out['cyN']=c.valid200
    out['hlN']=w.query("group=='HL' and source in ['515180','lagged']").set_index('Date').valid200
    out['cyAbove']=c.above200
    out['hlAbove']=w.query("group=='HL' and source in ['515180','lagged']").set_index('Date').above200
    out.to_csv(root/'breadth.csv',float_format='%.10f')
    print(out[['cy200','hl200','cyN','hlN','cyAbove','hlAbove']].tail(13))
    print(out[['cyN','hlN']].describe())
    return out
if __name__=='__main__':build()
