from test import *
def calc_width():
    x=pd.read_csv('breadth_inputs.csv',parse_dates=['date'])
    x['above']=(x.close>x.ma200).astype(float).mask(x.ma200.isna()|x.close.isna())
    g=x.groupby(['date','标的']).above
    z=g.agg(['mean','count','size']);z['coverage']=z['count']/z['size']
    save(z,'月度宽度覆盖')
    print(z.groupby(level=1).coverage.agg(['min','mean']))
    z=z['mean'].unstack()
    z[names[0]]=tgt.cy200.reindex(z.index)
    save(z,'各指数宽度')
    return z
def goal(begin,k,width,mode):
    d=m.loc[begin:].index
    M=tgt.loc[begin:];r=M.R
    D=M.index
    dates=pd.to_datetime(M.execution)
    assert d[0]==D[0]
    alts=[];info=[]
    for name in names[:k]:
        daily=pd.concat([p[name],m.HL],axis=1).pct_change(fill_method=None)
        vol=daily.rolling(120).std().loc[D]
        inv=vol.HL/vol.sum(axis=1)
        w=((width[name]-tgt.hl200).rolling(3).mean()*.5).clip(-.15,.15).loc[D]
        if mode=='只换波动':w=M['shift']
        if mode=='取消比值':u=(inv+w).clip(0,1)
        else:u=((inv-.20*(r>.7)).clip(0,1)+w).clip(0,1).mask(r<.35,.60)
        assert not u.isna().any() and not w.isna().any()
        risk=[]
        for t,j in u.items():
            x=daily.loc[:t].tail(60)
            assert not x.isna().any().any()
            risk.append((j*x.iloc[:,0]+(1-j)*x.HL).std()*np.sqrt(242))
        leverage=np.minimum(1,.18/np.array(risk))
        tot=pd.DataFrame({'成长目标':u*leverage,'红利预算':(1-u)*leverage})
        tot.index=dates
        final=tot.reindex(d)
        if mode!='取消比值' and name==names[0]:
            np.testing.assert_allclose(final.values,m.loc[begin:,['CY_goal','HL_goal']].values,atol=5e-8)
        alts.append(final.values)
        info.append(pd.DataFrame({'指数':name,'比值':r,'逆波动起点':inv,'宽度调整':w,'控波前比例':u,'波动率':risk,'总系数':leverage,'执行日':M.execution,'成长目标':u*leverage,'红利预算':(1-u)*leverage}))
    return np.stack(alts,axis=1),pd.concat(info)
if __name__=='__main__':
    w=calc_width()
    for start,k,tag in [('2022-02-28',4,'四只2022'),('2024-02-29',5,'五只2024')]:
        for mode in ['原目标','只换波动','各自宽度波动','取消比值']:
            goals=None
            if mode!='原目标':
                goals,detail=goal(start,k,w,mode);save(detail,tag+mode+'月度')
            v,x=simulation(start,p.iloc[:,:k],np.eye(k),goals)
            output(v,x,names[:k],tag+mode,True)
            if mode!='取消比值':np.testing.assert_allclose(v.iloc[:,0],ref.上限20.loc[start:]/ref.上限20.loc[start],atol=2e-7)
    save(pd.concat(summary),'信号检验')
