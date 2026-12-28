from test import *
def more():
    # 配对月收益抽样，所有组合共用同一历史月份。3或6个月一组，月度对数差年化后换算为相对财富变化率。
    hist=[]
    for tag,k in [('旧版V1两指数2017',2),('四指数2021',4),('五指数2023',5),('四ETF2021',4),('五ETF2023',5)]:
        v=read(tag+'净值').iloc[:,:k];z=v.groupby(v.index.to_period('M')).tail(1).iloc[:-1]
        r=np.log(z).diff().dropna().to_numpy()
        rng=np.random.default_rng(20261225)
        for block in [3,6]:
            a=rng.integers(0,len(r),size=(10000,int(np.ceil(len(r)/block))))
            sel=((a[:,:,None]+np.arange(block))%len(r)).reshape(10000,-1)[:,:len(r)]
            boot=r[sel].mean(axis=1)
            rel=np.expm1((boot-boot[:,0:1])*12)
            for j in range(1,k):
                hist.append(dict(试验=tag,标的=v.columns[j],区块月数=block,可用整月数=len(r),实际相对财富年化=np.expm1((r[:,j]-r[:,0]).mean()*12),下界=np.quantile(rel[:,j],.025),上界=np.quantile(rel[:,j],.975)))
    uncertainty=pd.DataFrame(hist);save(uncertainty,'配对月份重抽样')
    print(uncertainty.query('区块月数==3').round(4).to_string(index=False))
    # 2024反弹敏感性。将进取版当月目标切回原五参数配比，完整按日计价，不删除历史日期。
    for dt,tag,k in [('2021-06-30','四指数',4),('2023-09-28','五指数',5)]:
        dates=m.loc[dt:].index
        raw=m.loc[dt:,['CY_goal','HL_goal']].copy()
        for key,cond in [('仅9月2日改回原版',tgt.execution=='2024-09-02'),('全段低位改回原版',tgt.R<.35)]:
            d=tgt.loc[cond&(tgt.execution>dt)]
            alt=raw.copy()
            alt.loc[pd.to_datetime(d.execution)]=d[['cy_weight','hl_weight']].values
            nav,w=simulation(dt,p.iloc[:,:k],np.eye(k),np.repeat(alt.values[:,None,:],k,axis=1))
            output(nav,w,names[:k],tag+key,True)
    save(pd.concat(summary),'加仓敏感性')
    for tag,k in [('四指数2021',4),('五指数2023',5)]:
        v=read(tag+'净值').iloc[:,:k]
        a=read('hs300').loc[v.index].H00300
        u=m.loc[v.index].HL
        s=pd.concat([a,u],axis=1);save(stats(s),tag+'基准')
        print(stats(s).round(4))
        annual=v.groupby(v.index.year).tail(1)
        calc=annual.pct_change()
        packs=[]
        for y in annual.index.year:
            r=v.pct_change().fillna(0);r=r.loc[r.index.year!=y]
            tv=(1+r).prod()
            packs.append(pd.Series(tv/tv.iloc[0]-1,name=y))
        save(pd.DataFrame(packs),tag+'逐年剔除相对财富')
if __name__=='__main__':more()
