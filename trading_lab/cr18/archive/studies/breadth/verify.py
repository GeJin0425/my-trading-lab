"""用归档的月末复权价、移动均线与当期篮子核验宽度和四种组合。"""
from validate import *
from lag_rule import select,monthly
def verify():
    x=pd.read_csv(root/'stocks.csv',dtype={'code':str})
    x['month']=x.Date.str[:7]
    raw=pd.read_csv(root/'snapshot.csv',dtype={'code':str,'fund':str})
    h=monthly(select(raw),4)
    assert set(zip(h.month,h.code))==set(zip(x[x.source=='lagged'].month,x[x.source=='lagged'].code))
    for idx,group in [('cy','CY'),('hl','HL')]:
        q=x[(x.group==group)&(x.source.isin(['159915','515180','lagged']))&x.actual&x.ma200.notna()]
        valid=q.groupby('Date').size()
        k=(q.close>q.ma200).groupby(q.Date).sum()
        np.testing.assert_array_equal(valid,breadth[idx+'N'])
        np.testing.assert_array_equal(k,breadth[idx+'Above'])
        np.testing.assert_allclose(k/valid,breadth[idx+'200'])
    assert (breadth.index[:-1]==mi[mi>=pd.Timestamp(start)]).all()
    sig=signals()
    for k in focus:
        p=run(sig[k])
        assert p['cy'].min()>=-1e-8 and p['hl'].min()>=-1e-8 and (p.cy+p.hl).max()<=1+1e-8
        assert np.isin(np.flatnonzero(p.trade>0),me+1).all()
    v=stats(alloc({k:sig[k] for k in focus}))
    np.testing.assert_allclose(v.ann,[.13123953,.13556662,.12674988,.13193506],atol=1e-7)
    np.testing.assert_allclose(v.mdd,[-.49123074,-.48579138,-.34613101,-.31697404],atol=1e-7)
    print('Verified dated baskets, both breadth series, execution and returns.')
if __name__=='__main__':verify()
