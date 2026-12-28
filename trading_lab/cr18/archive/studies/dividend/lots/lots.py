"""Offline round-lot check. Needs instructions.csv, numpy and pandas."""
from pathlib import Path
import numpy as np, pandas as pd
root=Path(__file__).resolve().parent
codes=['159915','515180','510880','511260']
weights=['CY','CSIdiv','SHdiv','Bond','Cash']
a=pd.read_csv(root/'instructions.csv',index_col=0,parse_dates=[0])
p=a[['p'+k for k in codes]].values
div=a[['d'+k for k in codes]].values
pay=a[['pay'+k for k in codes]].apply(pd.to_datetime)
sig=a.signal.to_numpy(); reb=a.rebalance.to_numpy()
def charge(orders,minimum=.50):
    amounts=np.abs(orders)
    return np.where(amounts>1e-7,np.maximum(.001*amounts,minimum),0.)
def floor_q(v,price,lot):
    return np.floor(v/(price*lot)+1e-10)*lot if lot else v/price
def run(f,capital,lot=100,entry=True,write=False):
    ts=a[[f'A{f}_{k}' for k in weights]].values
    q=np.zeros(4)
    total_cash=capital
    sub_cash=0
    outstanding={}
    hist=[]
    for i,date in enumerate(a.index):
        prev=q.copy()
        credited=0.
        for k in np.flatnonzero(div[i]*prev>0):
            due=pay.iloc[i,k]
            assert due>=date
            amount=prev[k]*div[i,k]
            credited+=amount
            outstanding.setdefault(due,[]).append((amount,k>=2))
        for amount,is_sub in outstanding.pop(date,[]):
            total_cash+=amount
            sub_cash+=amount*is_sub
        due_total=sum(x[0] for block in outstanding.values() for x in block)
        before=total_cash+prev@p[i]
        change=0.; fees=0.; action='hold'; num=0
        if i==0 or reb[i]:
            action='initial' if i==0 else 'monthly'
            assert due_total==0
            w=ts[i]/ts[i].sum()
            net=before
            for _ in range(25):
                q=floor_q(w[:4]*net,p[i],lot)
                orders=(q-prev)*p[i]
                fees=charge(orders).sum() if entry or i else 0.
                if before-fees>=net-1e-7:break
                net=before-fees
            else:raise RuntimeError('target budget')
            total_cash=before-fees-q@p[i]
            sub_cash=(before-fees)*w[2:4].sum()-q[2:]@p[i,2:]
            change=np.abs(orders).sum()
            num=int(np.sum(np.abs(orders)>1e-7))
        elif sig[i]!=sig[i-1] and f:
            action='switch'
            old,new=(3,2) if sig[i] else (2,3)
            assert q[new]==0
            general=total_cash-sub_cash
            sale=q[old]*p[i,old]
            sellfee=float(charge(sale))
            avail=max(0,sub_cash+sale-sellfee)
            q[old]=0.
            q[new]=floor_q(max(0,min(avail/1.001,avail-.5)),p[i,new],lot)
            buy=q[new]*p[i,new]; buyfee=float(charge(buy))
            sub_cash=avail-buy-buyfee
            total_cash=general+sub_cash
            fees=sellfee+buyfee
            change=sale+buy
            num=int(sale>1e-7)+int(buy>1e-7)
            assert np.array_equal(prev[:2],q[:2])
        assert sub_cash>=-1e-6 and total_cash>=sub_cash-1e-6 and q.min()>=0
        assert q[3 if sig[i] else 2]==0
        if lot:assert np.all(q%lot==0)
        nav=total_cash+q@p[i]+due_total
        assert abs(nav-(before-fees+due_total))<1e-5
        if hist:
            control=hist[-1][1]+prev@(p[i]-p[i-1])+credited-fees
            assert abs(control-nav)<1e-5
        hist.append([date,nav,action,fees,change,num,credited,total_cash,sub_cash,due_total,*q,*(q*p[i]/nav)])
    h=pd.DataFrame(hist,columns=['Date','nav','action','fees','turnover','order_count','dividend','cash','sub_cash','receivable']+['qty'+k for k in codes]+['w'+k for k in codes]).set_index('Date')
    if write:
        h.to_csv(root/f'daily_A_{f}_{capital}.csv',float_format='%.9f')
    years=(h.index[-1]-h.index[0]).days/365.25
    final=h.nav.iloc[-1];draw=h.nav/h.nav.cummax()-1
    sub=h.sub_cash/h.nav
    off=(a.signal==0)&(h.index>=a.index[1])
    return dict(capital=capital,f=f,lot=lot,initial_fee=entry,terminal=final,CAGR=(final/capital)**(1/years)-1,MDD=draw.min(),
                annual_vol=h.nav.pct_change().std()*np.sqrt(242),cash_mean=(h.cash/h.nav).mean(),subcash_mean=sub.mean(),
                subcash_off=sub[off].mean(),bond_off=h.w511260[off].mean(),off_days=off.sum(),off_without_bond=(h.qty511260[off]==0).sum(),
                fees=h.fees.sum(),orders=h.order_count.sum(),dividends=h.dividend.sum(),
                endbond=h.qty511260.iloc[-1],endcash=h.cash.iloc[-1])
if __name__=='__main__':
    runs=[]
    for cap in [100000,1000000]:
        for f in [0,25,50]:
            runs.append(run(f,cap,write=True))
            runs.append(run(f,cap,lot=0))
            runs.append(run(f,cap,entry=False))
    z=pd.DataFrame(runs)
    z.to_csv(root/'lots_summary.csv',index=False,float_format='%.10f')
    print(z[(z.lot==100)&z.initial_fee].round(6).to_string(index=False))
    print(z[['capital','f','lot','initial_fee','CAGR','MDD']].round(6).to_string(index=False))
