from run import *
def model(period='2020-09-30',fee=.001):
    # 以当时可用的防守资金为限，长债占全账户的比例在调仓时设上限。
    t=df.loc[period:]
    units=['国债','短融','银华','国债20短融40银华40']
    param=[(1,0),(0,1),(0,0),(-.2,.5),(.1,.5),(.2,.5),(.3,.5),(.4,.5),(.2,1),(.2,0),(.25,.5),(.5,.5)]
    units+=['上限10','上限20','上限30','上限40','上限20余短融','上限20余银华','上限25','上限50']
    y=np.array(param)
    def mix(amount):
        a=np.minimum(amount,y[:,0])
        a=np.where(y[:,0]<0,-y[:,0]*amount,a)
        r=amount-a
        return np.c_[a,r*y[:,1],r*(1-y[:,1])]
    init=start.loc[period].values
    x=np.zeros((len(units),7))
    x[:,:3]=init[:3]
    x[:,3:6]=mix(init[3]);x[:,6]=init[4]
    hist=np.empty((len(t),len(units),7));hist[0]=x
    z=t.iloc[:,:6].pct_change(fill_method=None).fillna(0).values+1
    on=t.S5.values
    target=t[['CY_goal','HL_goal']].values
    for j,dt in enumerate(t.index[1:],1):
        x[:,:6]*=z[j]
        gross=x.sum(axis=1)
        if np.isfinite(target[j,0]):
           c,d=target[j]
           aim=np.zeros_like(x)
           aim[:,0]=c;aim[:,6]=max(0,1-c-d)
           if on[j]:aim[:,2]=d
           else:aim[:,3:6]=mix(d)
           cost=np.abs(aim[:,:6]*gross[:,None]-x[:,:6]).sum(axis=1)*fee
           x=aim*(gross-cost)[:,None]
        elif on[j]!=on[j-1]:
           if on[j]:
              x[:,2]=x[:,3:6].sum(axis=1)*(1-fee)/(1+fee)
              x[:,3:6]=0
           else:
              d=x[:,2]*(1-fee)/(1+fee)
              net=gross-x[:,2]+d
              x[:,3:6]=mix(d/net)*net[:,None]
              x[:,2]=0
        hist[j]=x
    v=pd.DataFrame(hist.sum(axis=2),index=t.index,columns=units)
    ww=hist/hist.sum(axis=2)[:,:,None]
    ref=sim(period)[0]
    np.testing.assert_allclose(v.iloc[:,:4],ref[units[:4]],rtol=1e-10,atol=1e-10)
    return v,ww
def diagnosis():
    v,w=model()
    st=stats(v);st['日均长债仓位']=w[:,:,3].mean(axis=0)
    st['长债仓位最大值含漂移']=w[:,:,3].max(axis=0)
    st['最近长债仓位']=w[-1,:,3]
    print(st.to_string())
    export(st,'长债仓位上限测试')
    out=v.copy()
    out[['创业板','初始红利','上证红利','国债持仓','短融持仓','银华持仓','现金']]=w[:,5,:]
    export(out,'长债仓位上限净值和20上限仓位')
    print(w[-1,5,:])
    print('2025-04-07',v.pct_change().loc['2025-04-07'].to_string())
    mask=pd.Series(w[:,0,3],index=v.index).shift(1)>0
    a=df.reindex(v.index)
    d=a.iloc[:,:6].pct_change()
    m=mask & (d.CY<=-.02)
    export(pd.concat([d.loc[m,['CY','511260','511360','511880']],v.pct_change().loc[m,['国债','短融','银华','上限20']]],axis=1),'创业板跌幅不小于2%的持防守仓交易日')
    print('days',m.sum(),'positive bonds',sum(d['511260'][m]>0),'negative bonds',sum(d['511260'][m]<0),'zero',sum(d['511260'][m]==0))
    pred=[]
    for lim in [0,.1,.2,.25,.3,.4,.5,1]:
        b=w[-1,0,3]
        long=min(lim,b)
        short=(b-long)*.5
        pred.append(dict(limit=lim,CY=1-b,long=long,short=short,money=short,shock50=-(long*7.56+short*.33)*.005,shock100=-(long*7.56+short*.33)*.01))
    export(pd.DataFrame(pred),'当前仓位假设重配及债券利率冲击')
    dates=list(a.groupby(a.index.year).tail(1).index)
    prefix=[a.index[0]]+dates[:-1]
    annual=pd.DataFrame([periods(v,i,j) for i,j in zip(prefix,dates)])
    export(annual,'按上限分年对比')
    print(annual[['结束','十年期收益率变动bp','国债','短融','银华','上限20']].round(5))
    print('2022起',stats(v.loc['2022-01-28':]).loc['上限20'])
if __name__=='__main__':diagnosis()
