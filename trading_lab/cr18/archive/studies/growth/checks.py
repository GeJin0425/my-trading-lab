from test import *
def legacy():
    o=read('old').loc['2017-09-01':]
    b=p.iloc[:,:2].loc[o.index].copy(); px=b.copy()
    for k in ['510880','511260']:px[k]=m[k]
    X=np.array([np.eye(2)[j].tolist()+[0,0,0] for j in range(2)])
    X[:,:2]*=o.基准创业板仓.iloc[0];X[:,2]=o.基准上证红利仓.iloc[0];X[:,3]=o.基准防守仓.iloc[0];X[:,4]=o.基准现金仓.iloc[0]
    r=px.pct_change().fillna(0).values+1
    s=m.loc[o.index,'S5'].values
    tar=m.loc[o.index,['CY_goal','HL_goal']].values
    z=[X.sum(axis=1)];fee=.001
    for j in range(1,len(o)):
        X[:,:4]*=r[j];g=X.sum(axis=1)
        if np.isfinite(tar[j,0]):
            a,h=tar[j];t=X*0;t[:,:2]=np.eye(2)*a;t[:,2 if s[j] else 3]=h;t[:,4]=max(0,1-a-h)
            X=t*(g-np.abs(t[:,:4]*g[:,None]-X[:,:4]).sum(axis=1)*fee)[:,None]
        elif s[j]!=s[j-1]:
            A,B=(3,2) if s[j] else (2,3)
            X[:,B]=X[:,A]*(1-fee)/(1+fee);X[:,A]=0
        z.append(X.sum(axis=1))
    v=pd.DataFrame(z,index=o.index,columns=b.columns)
    np.testing.assert_allclose(v.iloc[:,0],o.国债/o.国债.iloc[0],atol=1e-8)
    save(v,'旧版V1两指数2017净值');save(stats(v),'旧版V1两指数2017汇总')
    print('V1',stats(v).round(5).to_string())
    return v
def sensitivity(v,k):
    print(k)
    a=v.pct_change().fillna(0);idx=v.index
    x=a.loc[(idx>'2024-09-23')&(idx<='2024-10-08')]
    print('burst',((1+x).prod()-1).values)
    annual=pd.DataFrame()
    for f,t in [('2024-09-24','2024-10-08'),('2024-01-01','2024-12-31')]:
        r=a.copy();r.loc[f:t]=0.
        y=ylen=(len(a)-1-len(a.loc[f:t]))/242
        tot=(1+r).prod()
        annual[f+'至'+t+'去除后累计']=tot-1
        annual[f+'至'+t+'去除后相对财富']=tot/tot.iloc[0]-1
    for years in [1,2]:
        z=v.groupby(idx.to_period('M')).tail(1)
        z=z.iloc[:-1] # 末月未结束
        ret=z.pct_change(12*years).dropna()
        annual[str(years)+'年滚动窗口数']=len(ret)
        annual[str(years)+'年跑赢创业板指次数']=ret.gt(ret.iloc[:,0],axis=0).sum()
        annual[str(years)+'年超额收益中位数']=ret.sub(ret.iloc[:,0],axis=0).median()
    print(annual.round(4).to_string())
    save(annual,k+'稳健性')
if __name__=='__main__':
    y=legacy()
    et=read('etfs')
    e4=run('2021-07-30',et[names[:4]],'四ETF2021',False,True)
    e5=run('2023-09-28',et[names],'五ETF2023',False,True)
    alt=run('2023-09-28',et.iloc[:,[0,1,2,5,6]],'五ETF另选',False)
    z=run('2021-07-30',p[names[:4]],'四指数2021年7月',True)
    save(pd.concat(summary),'基金检验')
    sensitivity(y,'旧版V1两指数2017')
    for k,n in [('三指数2020',3),('四指数2021',4),('五指数2023',5),('四ETF2021',4)]:
        sensitivity(read(k+'净值').iloc[:,:n],k)
