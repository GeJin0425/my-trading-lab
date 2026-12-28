"""成长仓动态配置。Python 3, pandas, numpy。读本目录快照。"""
from pathlib import Path
import os
import pandas as pd
import numpy as np
H=Path(__file__).resolve().parent
os.chdir(H)
def read(f):return pd.read_csv(H/(f+'.csv'),index_col=0,parse_dates=[0])
def save(s,f,index=True):s.to_csv(H/(f+'.csv'),index=index,encoding='utf-8-sig',float_format='%.12f')
m=read('market')
ref=read('ref')
ix=read('indices')
et=read('etfs')
bw=read('各指数宽度')
hs=read('hs300').H00300
t=read('monthly')
ids=['399606','000688CNY01','CN2673','931643CNY01']
names={'V2':'进取增强 V2','CY50':'创业板50','SC50':'双创50','K50':'科创50','EQ':'固定各半','RS':'相对强弱','BW':'均线宽度','REV':'一年分位回归','TREND':'分位追强','MIX':'三信号平均','HALF':'半年分位回归','BIN':'半年分位全切','HS300':'沪深300全收益'}
main=list(names)[:-1]
core=main[5:]
start='2021-08-02'
end='2026-12-25'
M=m.loc[start:end]
exe=M.index[M.CY_goal.notna()]
obs=m.index[m.index.get_indexer(exe)-1]
assert (pd.to_datetime(t.loc[obs].execution).to_numpy()==exe.to_numpy()).all()
assert all(obs.to_period('M')!=exe.to_period('M'))
assert len(exe)==65 and len(M)==1310 and M.index[0]==exe[0] and M.index[-1]==pd.Timestamp(end)
def prices(use_etf=False):
    a=et[['创业板指','科创50','创业板50','双创50']] if use_etf else ix[ids]
    return pd.concat([a,M[['510880','511260','511360','511880']]],axis=1).loc[M.index]
def build():
    # 比值与动量以全收益指数计算。为规避发布前回溯，仅使用科创50发布日起的数据。
    r=(ix[ids[0]]/ix[ids[1]]).loc['2020-07-23':]
    g=bw['创业板指']-bw['科创50']
    z=pd.DataFrame(index=obs);z.index.name='信号日'
    z['执行日']=exe
    z['成长目标']=M.loc[exe,'CY_goal'].values;z['红利预算']=M.loc[exe,'HL_goal'].values
    z['创业板宽度']=bw.创业板指;z['科创50宽度']=bw.科创50
    z['宽度差3月']=g.rolling(3).mean();z['全收益比值']=r
    u=pd.DataFrame(index=obs)
    for n in [60,120,242]:
        v=r.pct_change(n,fill_method=None).loc[obs]
        z['相对强弱'+str(n)]=v
        u['强弱'+str(n)]=.5+.25*np.sign(v)
    for n in [1,3,6]:
        u['宽度'+str(n)]=(.5+g.rolling(n).mean()).clip(0,1)
    for n in [121,242,484,726]:
        p=(r.rolling(n).rank(method='average')-1)/(n-1)
        z['分位'+str(n)]=p
        u['回归'+str(n)]=1-p;u['追强'+str(n)]=p
    a=pd.DataFrame({'V2':1.,'CY50':0.,'SC50':0.,'K50':0.,'EQ':.5,'RS':u.强弱120,'BW':u.宽度3,'REV':u.回归242,'TREND':u.追强242},index=obs)
    a['MIX']=a[['RS','BW','REV']].mean(axis=1)
    a['HALF']=u.回归121
    a['BIN']=(a.HALF>.5).astype(float)+.5*(a.HALF==.5)
    assert a[main].notna().all().all()
    for col in ['强弱60','强弱242','宽度1','宽度6','追强121']:a[col]=u[col]
    a['强弱全切换']=.5+.5*np.sign(z.相对强弱120)
    a['宽度强侧75']=.5+.25*np.sign(z.宽度差3月)
    a['回归限幅']=a.REV.clip(.25,.75)
    a['强弱与宽度']=(a.RS+a.BW)/2
    a['三项同向']=(a.RS+a.BW+a.TREND)/3
    a['反向强弱']=1-a.RS
    a['反向宽度']=1-a.BW
    for j in [0.25,0.75]:a['固定创业板'+str(int(j*100))]=j
    assert a.notna().all().all()
    assert (a>=0).all().all() and (a<=1).all().all()
    return z,a,u
z,signals,aux=build()
def simulate(sig=signals,use_etf=False,fee=.001,first=start,delay=0):
    # sig 中动态组合为成长仓内部创业板指目标，两个独立对照分别放在第三列、第四列
    names0=list(sig);n=len(names0)
    ids0=m.index.get_indexer(sig.index)+1+delay
    ds=m.index[ids0]
    T=M.loc[first:]
    assert T.index[0]==ds[0]
    locs=T.index.get_indexer(ds)
    assert (locs>=0).all()
    aset=prices(use_etf).loc[T.index]
    assert aset.notna().all().all()
    ret=aset.pct_change(fill_method=None).fillna(0).values+1
    tar=M.loc[exe[obs.get_indexer(sig.index)],['CY_goal','HL_goal']].to_numpy()
    day=T.S5.to_numpy()
    target=np.zeros((len(sig),n,9),float)
    target[:,:,0]=sig.values;target[:,:,1]=1-sig.values
    for j,col in enumerate(['CY50','SC50']):
        if col in names0:
            f=names0.index(col);target[:,f,:2]=0;target[:,f,j+2]=1
    target[:,:,:4]*=tar[:,0,None,None]
    d=tar[:,1]
    target[:,:,4]=(day[locs]*d)[:,None]
    defense=(1-day[locs])*d
    target[:,:,5]=np.minimum(.20,defense)[:,None]
    target[:,:,6]=target[:,:,7]=np.maximum(0,defense-.20)[:,None]/2
    target[:,:,8]=np.maximum(0,1-tar.sum(axis=1))[:,None]
    assert (target>=0).all()
    np.testing.assert_allclose(target.sum(axis=2),1,atol=2e-10)
    x=target[0].copy()
    hist=np.zeros((len(T),n,9));hist[0]=x
    trades=np.zeros((len(T),n,2));fees=np.zeros((len(T),n))
    monthly={v:i for i,v in enumerate(locs)}
    for j in range(1,len(T)):
        x[:,:8]*=ret[j]
        gross=x.sum(axis=1)
        if j in monthly:
            y=target[monthly[j]]
            traded=np.abs(y[:,:8]*gross[:,None]-x[:,:8])
            trades[j,:,0]=traded[:,:4].sum(axis=1)/gross
            trades[j,:,1]=traded[:,4:].sum(axis=1)/gross
            cost=traded.sum(axis=1)*fee
            x=y*(gross-cost)[:,None]
        elif day[j]!=day[j-1]:
            if day[j]:
                sale=x[:,5:8].sum(axis=1)
                buy=sale*(1-fee)/(1+fee)
                x[:,4]=buy
                x[:,5:8]=0
            else:
                sale=x[:,4].copy()
                buy=sale*(1-fee)/(1+fee)
                net=gross-sale+buy
                x[:,5]=np.minimum(.2*net,buy)
                x[:,6]=x[:,7]=(buy-x[:,5])/2
                x[:,4]=0
            trades[j,:,1]=(sale+buy)/gross
        fees[j]=gross-x.sum(axis=1)
        hist[j]=x
    assert hist.min()>=-1e-12
    value=hist.sum(axis=2)
    np.testing.assert_allclose((fees/(value+fees)),trades.sum(axis=2)*fee,atol=1e-12)
    w=hist/value[:,:,None]
    np.testing.assert_allclose(w[locs],target,atol=1e-10)
    def frame(arr):return pd.DataFrame(arr,index=T.index,columns=names0)
    nav=frame(value/value[:1])
    if first==start and not use_etf and fee==.001 and not delay and 'V2' in nav:
        np.testing.assert_allclose(nav.V2,ref.上限20.loc[start:]/ref.上限20.loc[start],atol=1e-9,rtol=1e-9)
        baseline=w[:,names0.index('V2'),:][:,[0,4,5,6,7,8]]
        np.testing.assert_allclose(baseline,ref.loc[start:,['创业板','上证红利','国债持仓','短融持仓','银华持仓','现金']],atol=1e-9)
    return nav,w,frame(trades[:,:,0]),frame(trades[:,:,1])
def stats(v):
    days=(v.index[-1]-v.index[0]).days/365.25
    v=v/v.iloc[0]
    ret=v.pct_change(fill_method=None);dd=v/v.cummax()-1
    s=pd.DataFrame({'年化收益':v.iloc[-1]**(1/days)-1,'最大回撤':dd.min(),'年化波动':ret.std()*242**.5,'期末净值':v.iloc[-1],'最差日':ret.min(),'最差20日':v.pct_change(20).min(),'回撤谷底':dd.idxmin()})
    s['回撤起点']=[v[k].loc[:s.回撤谷底[k]].idxmax() for k in v]
    s['年化差V2']=s.年化收益-s.年化收益.V2
    s['回撤差V2']=s.最大回撤-s.最大回撤.V2
    s['年化差等权']=s.年化收益-s.年化收益.EQ
    s['回撤差等权']=s.最大回撤-s.最大回撤.EQ
    s['开始']=v.index[0];s['结束']=v.index[-1]
    s['交易日数']=len(v)
    return s
if __name__=='__main__':
    v,w,g,f=simulate()
    a=v[main].copy()
    a['HS300']=hs.loc[a.index]/hs.loc[a.index[0]]
    save(a,'nav');save(a/a.cummax()-1,'dd')
    years=(v.index[-1]-v.index[0]).days/365.25
    s=stats(a)
    s['成长双边成交额每年']=g.sum()/years
    s['总双边成交额每年']=(g+f).sum()/years
    s['成长平均权重']=pd.Series(w[:,:,:4].sum(axis=2).mean(axis=0),index=v.columns)
    s.insert(0,'名称',[names[n] for n in s.index])
    save(s,'主结果');print(s.iloc[:,0:5].round(5).to_string())
    a0=['V2','K50','EQ']+core
    tot=w[:,:,:4].sum(axis=2)
    pct=pd.DataFrame(np.divide(w[:,:,0],tot,where=tot>0,out=np.zeros_like(tot)),index=v.index,columns=v.columns)
    print('zero days',np.sum(tot[:,0]==0))
    ww=pct[a0].copy()
    ww['Total']=tot[:,0]
    save(ww,'weights')
    arr=[]
    for i,n in enumerate(main):
        table=pd.DataFrame(w[:,i,:],index=v.index,columns=['创业板指','科创50','创业板50','双创50','上证红利','国债ETF','短融ETF','银华日利','控波现金'])
        table['成长合计']=tot[:,i];table['策略']=n;table['净值']=v[n]
        table['成长交易占比']=g[n];table['红利防守交易占比']=f[n]
        arr.append(table)
    save(pd.concat(arr),'逐日持仓')
    save(z.join(signals[a0]),'月末信号')
    save(z.join(signals),'全部信号及参数')
    save(pd.DataFrame({'code':list(names),'名称':list(names.values())}),'图例',False)
    save(stats(v),'参数试验')
    print(z.join(signals[a0]).tail(2).T)
    print(s[['成长双边成交额每年','总双边成交额每年','回撤起点','回撤谷底']])
    print(ww.tail(1).T)
