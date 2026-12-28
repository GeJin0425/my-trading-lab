"""用同一策略比较成长持仓。仅依赖本目录快照、Python、pandas 和 numpy。"""
from pathlib import Path
import os
import pandas as pd, numpy as np
os.chdir(Path(__file__).resolve().parent)
def read(f):return pd.read_csv(f+'.csv',index_col=0,parse_dates=[0])
def save(x,f):x.to_csv(f+'.csv',encoding='utf-8-sig',float_format='%.10f')
m=read('market');ref=read('ref');idx=read('indices')
tgt=read('monthly').dropna(subset=['execution'])
names=['创业板指','创业板50','科创50','双创50','科创100']
ids=['399606','CN2673','000688CNY01','931643CNY01','000698CNY010']
p=idx[ids].copy();p.columns=names
np.testing.assert_allclose(p.loc[ref.index,names[0]],m.loc[ref.index,'CY'],atol=1e-8)
def simulation(begin,prices,proportions,goals=None,fee=.001):
    d=m.loc[begin:].copy()
    assert str(d.index[0].date())==begin
    dt=d.index
    cash=['510880','511260','511360','511880']
    r=pd.concat([prices.loc[dt],d[cash]],axis=1)
    assert r.notna().all().all()
    rate=r.pct_change(fill_method=None).fillna(0).values+1
    a=np.array(proportions,dtype=float)
    N,k=a.shape
    assert np.allclose(a.sum(axis=1),1) and k==len(prices.columns)
    target=d[['CY_goal','HL_goal']].values
    if goals is None:goals=np.repeat(target[:,None,:],N,axis=1)
    assert np.array_equal(np.isnan(goals[:,:,0]),np.repeat(np.isnan(target[:,0])[:,None],N,axis=1))
    on=d.S5.values
    x=np.zeros((N,k+5))
    s=ref.loc[begin]
    x[:,:k]=s.创业板*a
    x[:,k:]=s[['上证红利','国债持仓','短融持仓','银华持仓','现金']].values
    hist=np.zeros((len(d),N,k+5));hist[0]=x
    for j in range(1,len(d)):
        x[:,:-1]*=rate[j]
        gross=x.sum(axis=1)
        if np.isfinite(target[j,0]):
            c,g=goals[j].T
            y=np.zeros_like(x)
            y[:,:k]=a*c[:,None];y[:,-1]=np.maximum(0,1-c-g)
            if on[j]:y[:,k]=g
            else:
                y[:,k+1]=np.minimum(.20,g)
                y[:,k+2]=y[:,k+3]=(g-y[:,k+1])*.5
            cost=np.abs(y[:,:-1]*gross[:,None]-x[:,:-1]).sum(axis=1)*fee
            x=y*(gross-cost)[:,None]
        elif on[j]!=on[j-1]:
            if on[j]:
                x[:,k]=x[:,k+1:k+4].sum(axis=1)*(1-fee)/(1+fee)
                x[:,k+1:k+4]=0
            else:
                g=x[:,k]*(1-fee)/(1+fee);net=gross-x[:,k]+g
                x[:,k+1]=np.minimum(.20*net,g)
                x[:,k+2]=x[:,k+3]=(g-x[:,k+1])*.5
                x[:,k]=0
        hist[j]=x
    v=pd.DataFrame(hist.sum(axis=2),index=dt)
    w=pd.DataFrame(hist[:,:,:k].sum(axis=2)/v.values,index=dt)
    assert hist.min()>-1e-10 and np.isclose(v.iloc[0],1).all()
    return v/v.iloc[0],w
def stats(v):
    years=(v.index[-1]-v.index[0]).days/365.25
    dd=v/v.cummax()-1
    r=v.pct_change(fill_method=None)
    a=pd.DataFrame({'年化':(v.iloc[-1]/v.iloc[0])**(1/years)-1,'最大回撤':dd.min(),'年化波动':r.std()*242**.5,'最低点':dd.idxmin(),'最差单日':r.min(),'累计':v.iloc[-1]/v.iloc[0]-1,'最差20日':v.pct_change(20).min()})
    a['回撤起点']=[v[k].loc[:a.loc[k,'最低点']].idxmax() for k in v]
    return a
def output(v,w,nm,tag,pr=False):
    v.columns=w.columns=nm
    a=stats(v);a['平均成长仓']=w.mean()
    a['较首项年化差']=a.年化-a.年化.iloc[0]
    a['较首项回撤差']=a.最大回撤-a.最大回撤.iloc[0]
    a['起点']=v.index[0];a['截止']=v.index[-1]
    a['日数']=len(v)
    a['试验']=tag
    if pr:print(tag);print((a[['年化','最大回撤','年化波动','较首项年化差','较首项回撤差']]*100).round(3).to_string())
    save(v,tag+'净值')
    summary.append(a)
    return v
summary=[]
def run(begin,P,tag,check=False,pr=False):
    k=P.shape[1]
    a=np.eye(k).tolist()
    labels=list(P.columns)
    for j in range(2,k):
        for z in [.2,.5]:
            a.append(((1-z)*np.eye(k)[0]+z*np.eye(k)[j]).tolist())
            labels.append('创业板指'+str(round(100*(1-z)))+'%+'+P.columns[j]+str(round(100*z))+'%')
    v,w=simulation(begin,P,a)
    if check:
        np.testing.assert_allclose(v[0],ref.上限20.loc[begin:]/ref.上限20.loc[begin],rtol=3e-9)
        np.testing.assert_allclose(w[0],ref.创业板.loc[begin:],atol=3e-9)
    v=output(v,w,labels,tag,pr)
    s=stats(P.loc[begin:]);s['与创业板日收益相关度']=P.loc[begin:].pct_change().corr().iloc[0];s['与中证红利日收益相关度']=P.loc[begin:].pct_change().corrwith(m.HL.loc[begin:].pct_change())
    save(s,tag+'单持')
    if pr:print((s[['年化','最大回撤','年化波动','与创业板日收益相关度']]*100).round(2))
    q=pd.concat([v.iloc[[0]],v.groupby(v.index.year).tail(1)])
    save(q.pct_change().iloc[1:],tag+'分年')
    return v
if __name__=='__main__':
    live3=run('2020-09-30',p.iloc[:,:3],'三指数2020',True,True)
    live4=run('2021-06-30',p.iloc[:,:4],'四指数2021',True,True)
    live5=run('2023-09-28',p,'五指数2023',True,True)
    run('2023-08-31',p,'五指数2023年8月',True)
    run('2024-12-31',p,'五指数2025',True)
    run('2022-01-28',p.iloc[:,:4],'四指数2022',True)
    save(pd.concat(summary),'全部汇总')
