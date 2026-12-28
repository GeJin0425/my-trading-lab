from rules import *
starts={'long':'2013-03-07','live':'2017-08-31','cash':'2011-12-30'}
intro=pd.Timestamp('2017-08-24')
h=read('bond_index').H11077
b=read('b').close.reindex(daily).ffill()
hybrid=pd.concat([h,b.loc[intro:].iloc[1:]*h.iloc[-1]/b[intro]])
cp=pd.concat([q[['CYTR','HLTR']],read('px').tr,hybrid.rename('Bond')],axis=1)
hist=read('flags')
def make_s5(early=False,nd=250,nr=14,dip=-2.5,cold=30,sell=6):
    z=read('qfq').qfq_close.round(3)
    g=z.diff().fillna(0)
    r=(g.clip(lower=0).ewm(alpha=1/nr).mean()/g.abs().ewm(alpha=1/nr).mean()*100).values
    v=((z/z.rolling(nd).mean()-1)*100).values
    f=np.zeros(len(daily),dtype=int)
    for j in range(daily.get_loc('2011-12-30' if early else '2013-02-20'),len(daily)-1):
        if daily[j+1]==pd.Timestamp('2018-08-17'):f[j+1]=f[j]
        else:f[j+1]=(v[j]<sell) if f[j] else (v[j]<dip or r[j]<cold)
    return pd.Series(f,index=daily)
S5=make_s5()
assert S5.equals(hist.S5)
old=make_s5(True)
def getinit(start):
    if start==pd.Timestamp(starts['cash']):return read('init').iloc[0].values
    a=obs[obs.execution<=str(start.date())].iloc[-1]
    x=np.array([a.cy_weight,a.hl_weight,0,0,a.cash])
    x[:2]*=cp.loc[start].values[:2]/cp.loc[pd.Timestamp(a.execution)].values[:2]
    return x/x.sum()
def simulate(models=A,span='live',fee=.001,lag=0,flag=None,delay_order=0):
    # lag延迟上层月单，delay_order仅延迟S5
    cal=daily[daily>=starts[span]]
    if flag is None:flag=old if span=='cash' else S5
    on=flag.shift(delay_order).loc[cal].to_numpy(bool)
    calp=cp.loc[cal].copy()
    cash=span=='cash'
    if cash:calp['Bond']=1.
    assert calp.notna().all().all()
    growth=calp.pct_change().fillna(0).to_numpy()+1.
    schedule={daily[daily.get_loc(d)+lag]:index for index,d in enumerate(execs) if daily.get_loc(d)+lag<len(daily)}
    cw=np.stack([t.loc[regular,'cy_weight'].values for t in models.values()],axis=1)
    hw=np.stack([t.loc[regular,'hl_weight'].values for t in models.values()],axis=1)
    x=np.repeat(getinit(cal[0])[:,None],len(models),axis=1)
    # 栏依次为创业板、初始中证红利、上证红利、国债或防守现金、外层现金、净值、成交额占比
    data=np.zeros((len(cal),7,len(models)))
    data[0,:5]=x;data[0,5]=1
    k=3 if cash else 4
    for j,d in enumerate(cal[1:],1):
        x[:4]*=growth[j,:,None]
        tot=x.sum(axis=0)
        trade=0.
        if d in schedule:
            hidx=schedule[d]
            y=np.zeros_like(x);y[0]=cw[hidx];y[2 if on[j] else 3]=hw[hidx]; y[4]=np.maximum(0,1-cw[hidx]-hw[hidx])
            trade=np.abs(x[:k]/tot-y[:k]).sum(axis=0)
            x=y*tot*(1-fee*trade)
        elif on[j]!=on[j-1]:
            a,c=(3,2) if on[j] else (2,3)
            val=x[a]*(1-fee*(a<k))/(1+fee*(c<k))
            trade=(x[a]*(a<k)+val*(c<k))/tot
            x[a]=0;x[c]=val
        if d==intro and span=='long' and not on[j] and not on[j-1]:
            nxt=x[3]*(1-fee)/(1+fee)
            trade=trade+(nxt+x[3])/x.sum(axis=0)
            x[3]=nxt
        if d==pd.Timestamp('2018-08-17') and not cash:assert not np.any(trade)
        data[j,5]=x.sum(axis=0)
        data[j,:5]=x/data[j,5]
        data[j,6]=trade
    assert data.min()>-1e-9
    np.testing.assert_allclose(data[:,:5].sum(axis=1),1.,atol=1e-8)
    return pd.DataFrame(data[:,5],columns=list(models),index=cal),data
def stats(v,data=None):
    y=(v.index[-1]-v.index[0]).days/365.25
    z=v.iloc[-1]/v.iloc[0]
    dd=v/v.cummax()-1
    r=v.pct_change()
    m=pd.DataFrame(dict(CAGR=z**(1/y)-1,MDD=dd.min(),trough=dd.idxmin(),vol=r.std()*np.sqrt(242),final=z))
    m['Calmar']=m.CAGR/(-m.MDD)
    m['worstday']=r.min()
    m['worst20']=v.pct_change(20).min()
    if data is not None:
        m['mean_equity']=data[:,:3].sum(axis=1).mean(axis=0)
        m['avg_CY']=data[:,0].mean(axis=0)
        m['max_CY']=data[:,0].max(axis=0)
        m['turn']=data[1:,6].sum(axis=0)/y
        m['endCY']=data[-1,0]
    return m
if __name__=='__main__':
    z=[]
    for span in starts:
        v,data=simulate(span=span)
        if span!='cash':
            np.testing.assert_allclose(v.S5,read('check_'+span).S5,atol=1e-7)
        save(v,'nav_'+span)
        save(pd.DataFrame(data[:,0],index=v.index,columns=v.columns),'cy_'+span)
        save(v/v.cummax()-1,'dd_'+span)
        m=stats(v,data)
        print(span,m[['CAGR','MDD','vol','avg_CY','worst20']].round(4).to_string())
        m['sample']=span;z.append(m)
        if span!='cash':
            yr=v.groupby(v.index.year).tail(1).copy()
            yr.loc[v.index[0]]=v.iloc[0]
            save(yr.sort_index().pct_change().iloc[1:],'year_'+span)
    save(pd.concat(z),'summary')
