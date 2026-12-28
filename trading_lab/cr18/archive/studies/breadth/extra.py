from validate import *
# 单因子扰动，不用于改选模型
def variation(label,w,n=60,goal=.18,subsets=('all','late')):
    changes={}
    r=total.pct_change()
    vol=r.rolling(n).var().loc[mi]
    cov=r.CYTR.rolling(n).cov(r.HLTR).loc[mi]
    est=np.sqrt(freq*(w**2*vol.CYTR+(1-w)**2*vol.HLTR+2*w*(1-w)*cov))
    share=(goal/est).clip(0,1).where(mi>=pd.Timestamp(start),1)
    action=month(share*w,share*(1-w))
    action[days<pd.Timestamp(start)]=main['base_full'][days<pd.Timestamp(start)]
    v=run(action)
    return [dict(test=label,period=k,**score(v,a)) for k,a in [('all',start),('late',cut)]]
def checks2():
    w=main['smooth_full'][me,0]
    z=main['base_full'][me,0]
    rows=variation('central',w)
    for n in [40,90,120]:rows+=variation('vol_window_'+str(n),w,n)
    for cap in [.7,.8,.9]:
        rows+=variation('stock_sleeve_cap_'+str(cap),w.clip(1-cap,cap))
    for y in [1,2,3]:
        q=pd.Series(w-z).shift(y).fillna(0).values
        rows+=variation('delay_breadth_months_'+str(y),(z+q).clip(0,1))
    for lo,hi in [(.325,.70),(.375,.70),(.35,.65),(.35,.75)]:
        rows+=variation('bands_'+str(lo)+'_'+str(hi),(combo(lo,hi)[me,0]+w-z).clip(0,1))
    for label,q in [('no_ratio',risk()[me,0]+w-z),('no_inverse',.5+w-z+z-risk()[me,0]),('equal_plus_width',.5+w-z)]:
        rows+=variation(label,np.clip(q,0,1))
    t=pd.DataFrame(rows)
    t.to_csv(root/'extra.csv',index=False,float_format='%.8f')
    print(t.pivot(index='test',columns='period',values=['ann','mdd','vol']).round(5).to_string())
if __name__=='__main__':checks2()
