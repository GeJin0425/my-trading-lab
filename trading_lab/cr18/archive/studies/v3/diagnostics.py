from run import *
keep=['V2','CY50','SC50','K50','EQ','HALF','REV','BW','RS','TREND','MIX','BIN']
view=['V2','CY50','SC50','EQ','HALF','REV']
if __name__=='__main__':
    v,w,c,h=simulate()
    v=v[keep]
    alt=signals[keep]
    old=read('nav')
    np.testing.assert_allclose(v,old[keep],atol=2e-11)
    def section(q,label):
        s=stats(q);s.insert(0,'场景',label)
        return s
    rows=[]
    for method,is_etf,fee in [('原设定',False,.001),('零费',False,0.),('每边0.30%',False,.003),('每边0.50%',False,.005),('ETF净费后',True,.001),('ETF每边0.30%',True,.003)]:
        v1,_,_,_=simulate(alt,use_etf=is_etf,fee=fee)
        rows.append(section(v1,method))
        if method=='ETF净费后':
            save(v1,'ETF净值')
            print('ETF before 26');print(stats(v1.loc[:'2025-12-31'])[['年化收益','最大回撤']].round(4))
    samples=[('截至2024','2021-08-02','2024-12-31'),('截至2025','2021-08-02','2025-12-31'),('2022以来','2021-12-31',end),('2023以来','2022-12-30',end),('同上轮','2023-09-28',end),('2024以来','2023-12-29',end),('2025以来','2024-12-31',end)]
    for name,d1,d2 in samples:rows.append(section(v.loc[d1:d2],name))
    # 仅修改成长内部拆分，其他目标及成交日保持原样。采用上期拆分信号，首个交易日中性配置。
    lag=alt.copy()
    for col in core:lag[col]=alt[col].shift(1,fill_value=.5)
    lagged=simulate(lag)[0];rows.append(section(lagged,'内部信息滞后一个月'))
    ret=v.pct_change(fill_method=None);r=ret.iloc[1:]
    annual=(1+r).groupby(r.index.year).prod()-1;save(annual,'分年收益')
    logA=np.log(1+annual)
    decomp=logA.sub(logA.V2,axis=0)
    save(decomp,'相对V2对数收益贡献')
    print('年度');print((annual*100).round(3).to_string());print('2026贡献',decomp.iloc[-1]/decomp.sum())
    print('不同费率和时段')
    checks=pd.concat(rows);save(checks,'敏感性')
    for c0 in ['年化收益','最大回撤']:
        print((checks.pivot(columns='场景',values=c0).reindex(keep).T*100).round(3).to_string())
    # 仅用于收益归因。排除某时段的日收益后按相同历史仓位继续计算。
    gone=[]
    for year in annual.index.tolist()+['剔除2024反弹六日']:
        filter0=(r.index.year!=year) if isinstance(year,int) else ~((r.index>'2024-09-23')&(r.index<='2024-10-08'))
        y=r.loc[filter0]
        tv=(1+y).prod()
        q=pd.DataFrame({'剔除':year,'剩余天数':len(y),'累计':tv-1,'相对V2终值差':tv/tv.V2-1,'相对创业板50终值差':tv/tv.CY50-1,'相对各半终值差':tv/tv.EQ-1})
        gone.append(q)
    removed=pd.concat(gone);save(removed,'逐年剔除')
    print(removed.loc[['HALF','REV','BIN']].round(4).to_string())
    # 用完整自然月，去掉首端不足月及末端未结束月。统计重叠窗口，同时对差值做配对区块重抽样。
    e=v.groupby(v.index.to_period('M')).tail(1).iloc[:-1]
    rlog=np.log(e).diff().iloc[1:]
    assert len(rlog)==63
    rng=np.random.default_rng(20261225);blocks=[];rolling=[]
    for block in [3,6,12]:
        run=rng.integers(0,len(rlog),(10000,int(np.ceil(len(rlog)/block))))
        sel=((run[:,:,None]+np.arange(block))%len(rlog)).reshape(10000,-1)[:,:len(rlog)]
        sim=rlog.to_numpy()[sel].mean(axis=1)*12
        for baseline in ['V2','CY50','SC50','EQ','REV']:
            for col in core:
                if col==baseline:continue
                rel=np.expm1(sim[:,rlog.columns.get_loc(col)]-sim[:,rlog.columns.get_loc(baseline)])
                lo,hi=np.quantile(rel,[.025,.975])
                blocks.append(dict(参照=baseline,策略=col,块长月=block,月份数=len(rlog),年化相对财富=np.expm1((rlog[col]-rlog[baseline]).mean()*12),下界=lo,上界=hi))
    for length in [6,12,24,36]:
        yr=e.pct_change(length).dropna()
        for baseline in ['V2','CY50','SC50','EQ','REV']:
            for col in core:
                if col==baseline:continue
                res=yr[col]-yr[baseline]
                rolling.append(dict(参照=baseline,策略=col,窗口月数=length,次数=len(res),跑赢次数=(res>0).sum(),占比=(res>0).mean(),超额中位数=res.median(),最差超额=res.min(),最好超额=res.max()))
    b=pd.DataFrame(blocks);roll=pd.DataFrame(rolling)
    save(b,'配对区块重抽样',False);save(roll,'滚动区间',False)
    print(b.query("策略 in ['HALF','REV','BIN'] and 块长月==3").round(4).to_string(index=False))
    print(roll.query("策略 in ['HALF','REV','BIN'] and 窗口月数==12").round(4).to_string(index=False))
    # 考察更长的分位窗口。各方案在同一个月度调仓日直接按收盘目标启动。
    extra=[]
    for look in [484,726]:
        ids_=aux['回归'+str(look)].dropna().index
        sub=alt.loc[ids_].copy();sub['回归484']=aux.回归484
        if look==726: sub['回归726']=aux.回归726
        dt0=z.执行日.loc[ids_[0]].strftime('%Y-%m-%d')
        longV=simulate(sub,first=dt0)[0]
        comp=section(longV,str(look)+'日共同期')
        np.testing.assert_allclose(longV[keep],v.loc[dt0:]/v.loc[dt0],atol=1e-9)
        print(dt0,comp[['年化收益','最大回撤']].round(4).to_string());extra.append(comp)
    save(pd.concat(extra),'较长分位窗口')
    # 按信号逐次摊分至下个收盘调仓时点，观察相对二者各半组合差异
    r=v.loc[exe.union(v.index[-1:])].pct_change().iloc[1:]
    table=z[['执行日','成长目标','红利预算','分位121','分位242']].join(alt[core])
    table['截止日']=r.index
    for k in keep:table[k+'期收益']=r[k].to_numpy()
    for k in ['REV','HALF','BIN']:
        table[k+'全账户创业板']=alt[k]*table.成长目标
        table[k+'全账户科创']=table.成长目标-table[k+'全账户创业板']
        table[k+'相对各半']=table[k+'期收益']-table.EQ期收益
    save(table,'月度调仓及持有期收益')
    print(table.loc['2025-12-31':,['执行日','成长目标','BIN','HALF','REV','V2期收益','HALF期收益','REV期收益','EQ期收益']].round(4).to_string())
    print('HALF and REV vs CY50',stats(v).loc[['HALF','REV','BIN'],'年化收益']-stats(v).loc['CY50','年化收益'])
    for k in ['HALF','REV','BIN']:
        print(k,'max/min count',sum(alt[k]==1),sum(alt[k]==0),'average',alt[k].mean())
