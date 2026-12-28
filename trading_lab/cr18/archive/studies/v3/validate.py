from run import *
def verify():
    v=read('nav')
    a=read('逐日持仓')
    assert len(a)==1310*len(main)
    assert np.isclose(a.iloc[:,:9].sum(axis=1),1).all()
    eq=a[a.策略=='V2'].loc[exe]
    for k in main:
        q=a[a.策略==k]
        np.testing.assert_allclose(q.净值,v[k],rtol=0,atol=2e-11)
        np.testing.assert_allclose(q.loc[exe,['成长合计','上证红利','国债ETF','短融ETF','银华日利','控波现金']],eq[['成长合计','上证红利','国债ETF','短融ETF','银华日利','控波现金']],atol=2e-11)
        assert np.array_equal(q.上证红利>0,(M.S5==1))
    print('daily & monthly targets checked')
    # 分位信号逐月按相对净值小于末日的数量另算，不用滚动排名。独立地按单策略单位市值记账。
    for code,period in [('BIN',121),('HALF',121),('REV',242)]:
        a0=ix.loc['2020-07-23':,ids[0]]/ix.loc['2020-07-23':,ids[1]]
        xs={}
        for t0,d in zip(obs,exe):
            r=a0.loc[:t0].tail(period).to_numpy()
            assert len(r)==period
            pct=((r<r[-1]).sum()+((r==r[-1]).sum()-1)*.5)/(period-1)
            xs[d]=(1-pct) if code!='BIN' else (.5-.5*np.sign(pct-.5))
        np.testing.assert_allclose(pd.Series(xs).values,signals[code],atol=1e-11)
        P=prices().iloc[:,[0,1,4,5,6,7]].copy();P.columns=['C','K','D','B','F','Y'];P['cash']=1
        nav=[]
        valP=None;last=None
        for day,row in M.iterrows():
            price=P.loc[day].to_numpy()
            if valP is not None: holding=valP*price
            else:holding=None
            if day in xs:
                g=row.CY_goal;hl=row.HL_goal
                fixed=hl*(1-row.S5)
                b=min(.2,fixed)
                money=(fixed-b)/2
                goal=np.array([g*xs[day],g*(1-xs[day]),hl*row.S5,b,money,money,1-g-hl])
                value=1 if holding is None else holding.sum()-.001*np.abs(holding[:6]-goal[:6]*holding.sum()).sum()
                holding=value*goal
            elif row.S5!=last:
                if row.S5:
                    holding[2]=sum(holding[3:6])*.999/1.001
                    holding[3:6]=0
                else:
                    part=holding[2]*.999/1.001
                    holding[2]=0
                    b=min((holding.sum()+part)*.2,part)
                    holding[3:6]=[b,(part-b)/2,(part-b)/2]
            valP=holding/price;last=row.S5
            nav.append(holding.sum())
        np.testing.assert_allclose(nav,v[code].to_numpy(),atol=2e-11,rtol=0)
        print(code,'price and shares replication',np.max(np.abs(np.array(nav)-v[code].to_numpy())))
    print('single-sided growth total',M.CY_goal.count(),'switches',M.S5.diff().abs().sum(),'coincident',(M.CY_goal.notna()&(M.S5.diff().abs()==1)).sum())
def sweep():
    # 对半年和一年参数邻域做有限敏感性分析。限于首个信号前有足够历史的窗口。
    a=signals[['V2','CY50','SC50','EQ','HALF','REV']].copy()
    r=(ix[ids[0]]/ix[ids[1]]).loc['2020-07-23':]
    for period in [100,110,120,122,132,142,181,200,220,241,243,250]:
        a[str(period)+'日']=1-(r.rolling(period).rank()-1)/(period-1)
    for b in [.10,.20,.25]:
        a['半年限幅'+str(int(b*100))]=a.HALF.clip(b,1-b)
    a['半年一年平均']=(a.HALF+a.REV)*.5
    a['半年四分档']=(a.HALF*4).round()/4
    a['半年全切换']=(a.HALF>.5).astype(float)+.5*(a.HALF==.5)
    a['半年追强']=1-a.HALF
    a['向前一日取信号']=1-(r.rolling(121).rank().shift(1)-1)/120
    assert a.notna().all().all()
    x=simulate(a)[0];s=stats(x);s['截至2025年化']=stats(x.loc[:'2025-12-31']).年化收益
    s['ETF年化']=stats(simulate(a,use_etf=True)[0]).年化收益
    save(s,'分位参数邻域');print(s[['年化收益','最大回撤','截至2025年化','ETF年化']].round(4).to_string())
if __name__=='__main__':verify();sweep()
