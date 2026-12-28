"""Independent whole-lot ledger for four mainland ETFs. Uses only local CSV snapshots."""
from pathlib import Path
import pandas as pd
import numpy as np
HERE=Path(__file__).resolve().parent
CODES=['159915','515180','510880','511260']
read=lambda f: pd.read_csv(HERE/f,index_col=0,parse_dates=[0])
tape=read('market.csv')
calendar=tape.index
prices=tape[['p'+k for k in CODES]].to_numpy(float)
cash_events=tape[['d'+k for k in CODES]].to_numpy(float)
paid=tape[['pay'+k for k in CODES]].apply(pd.to_datetime)
rebal=tape.rebalance.to_numpy()
assert len(calendar)==1189 and rebal.sum()==59 and rebal[1]
def fees(v):
    return np.where(abs(v)>0,np.maximum(.50,.001*abs(v)),0.).sum()
def evaluate(signal,allocation,capital,fraction,compare=False):
    assert signal.index.equals(calendar) and signal.isin([0,1]).all()
    active=signal.to_numpy(dtype=int)
    targets=allocation[['cy','hl','reserve']].to_numpy(float)
    positions=np.zeros(4,dtype=int)
    free=float(capital)
    sub=0.
    pending={}
    ledger=[]
    for i,day in enumerate(calendar):
        close=prices[i]
        old=positions.copy()
        ex=old*cash_events[i]
        for k in np.flatnonzero(ex):
            due=paid.iloc[i,k]
            assert due>=day
            pending.setdefault(due,[]).append((ex[k],k>=2))
        for amount,tag in pending.pop(day,[]):
            free+=amount
            if tag:sub+=amount
        unpaid=sum(x[0] for batch in pending.values() for x in batch)
        value=free+old@close
        if i==0 or rebal[i]:
            assert unpaid==0
            a,h,reserve=targets[i]
            tactical=0. if i==0 else h*fraction
            w=np.array([a,h-tactical,active[i]*tactical,(1-active[i])*tactical,reserve])
            assert np.isfinite(w).all() and abs(w.sum()-1)<1e-7 and w.min()>=0
            w=w/w.sum()
            available=value
            for _ in range(25):
                positions=100*np.floor(w[:4]*available/(100*close)+1e-10).astype(int)
                cost=fees((positions-old)*close)
                if value-cost>=available-1e-7:break
                available=value-cost
            else:raise ValueError('insufficient budget')
            free=value-cost-positions@close
            sub=(value-cost)*(w[2]+w[3])-positions[2:]@close[2:]
        elif fraction and active[i]!=active[i-1]:
            sell,buy=(3,2) if active[i] else (2,3)
            balance=free-sub
            proceeds=old[sell]*close[sell]
            pool=max(0,sub+proceeds-fees(proceeds))
            positions[sell]=0
            positions[buy]=100*int(max(0,min(pool/1.001,pool-.5))/(100*close[buy])+1e-10)
            order=positions[buy]*close[buy]
            sub=pool-order-fees(order)
            free=balance+sub
        orders=(positions-old)*close
        cost=fees(orders)
        end=free+positions@close+unpaid
        assert abs(end-(value+unpaid-cost))<1e-5
        assert positions.min()>=0 and (positions%100==0).all()
        assert free+1e-6>=sub and sub>=-1e-6
        assert positions[3 if active[i] else 2]==0
        ledger.append([end,free,sub,cost,np.count_nonzero(orders),abs(orders).sum(),unpaid,*positions])
    df=pd.DataFrame(ledger,index=calendar,columns=['nav','cash','subcash','fees','orders','turnover','receivable']+CODES)
    # Verify daily NAV separately using changes in quantities, net order value and dividend entitlements.
    q=df[CODES].to_numpy()
    yesterday=np.vstack([np.zeros(4),q[:-1]])
    orders=(q-yesterday)*prices
    commission=np.where(orders!=0,np.maximum(.50,.001*abs(orders)),0.).sum(axis=1)
    running=capital+np.cumsum((cash_events*yesterday-orders).sum(axis=1)-commission)
    np.testing.assert_allclose(df.nav,running+(q*prices).sum(axis=1),atol=.00001,rtol=0)
    np.testing.assert_allclose(df.cash+df.receivable,running,atol=.00001,rtol=0)
    intramonth=~rebal.copy();intramonth[0]=False
    assert not orders[intramonth,:2].any()
    assert not orders[intramonth&(signal.diff()==0).to_numpy()].any()
    if compare:return df
    years=(calendar[-1]-calendar[0]).days/365.25
    off=(active==0)&(np.arange(len(signal))>0)
    bond_target=off&(allocation.hl.ffill().to_numpy()>0)
    equity=(q[:,:3]*prices[:,:3]).sum(axis=1)
    return dict(capital=capital,pct=round(100*fraction),terminal=df.nav.iloc[-1],
                cagr=(df.nav.iloc[-1]/capital)**(1/years)-1,maxdd=(df.nav/df.nav.cummax()-1).min(),
                vol=df.nav.pct_change().std()*np.sqrt(242),equity=(equity/df.nav).mean(),
                cash=(df.cash/df.nav).mean(),fees=df.fees.sum(),orders=df.orders.sum(),
                annual_turnover=(df.turnover.iloc[1:]/df.nav.iloc[1:]).sum()/years,
                defense_days=off.sum(),bond_target_days=bond_target.sum(),
                unfilled_bond_days=(df['511260'][bond_target]==0).sum())
