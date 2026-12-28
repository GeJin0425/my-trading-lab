"""Reconcile the six saved portfolios directly from quantity changes and cash flows."""
from pathlib import Path
import numpy as np,pandas as pd
root=Path(__file__).resolve().parent
def load(f):return pd.read_csv(root/f,index_col=0,parse_dates=[0])
a=load('instructions.csv')
codes=['159915','515180','510880','511260']
prices=a[['p'+key for key in codes]].to_numpy()
div=a[['d'+key for key in codes]].to_numpy()
for initial in [100000,1000000]:
    starts=[]
    for f in [0,25,50]:
        df=load(f'daily_A_{f}_{initial}.csv')
        assert df.index.equals(a.index)
        q=df[['qty'+k for k in codes]].to_numpy()
        starts.append(q[0])
        assert (q>=0).all() and (q%100==0).all()
        before=np.vstack((np.zeros(4),q[:-1]))
        trades=(q-before)*prices
        fee=np.where(trades!=0,np.maximum(.50,abs(trades)*.001),0.).sum(axis=1)
        income=(before*div).sum(axis=1)
        total_cash=initial+np.cumsum(income-trades.sum(axis=1)-fee)
        nav=(q*prices).sum(axis=1)+total_cash
        np.testing.assert_allclose(nav,df.nav,rtol=0,atol=.00001)
        np.testing.assert_allclose(total_cash,df.cash+df.receivable,rtol=0,atol=.00001)
        np.testing.assert_allclose(df.fees,fee,rtol=0,atol=.00001)
        assert (df.cash>=0).all()
        nonreb=~a.rebalance.values
        nonreb[0]=False
        assert (trades[nonreb,:2]==0).all()
        assert (trades[nonreb & (a.signal.diff().fillna(0)==0),:]==0).all()
        print(initial,f,round(nav[-1],2),'confirmed')
    assert np.array_equal(starts[0],starts[1]) and np.array_equal(starts[0],starts[2])
