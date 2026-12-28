from model import *
g=rules(); focus=['M','S5','S6','S4','S7','F','S9','S15','L','T','R','U','P']
def flags(rounded=True):
    h=I if rounded else indicators(rounding=False)
    return pd.DataFrame({k:signal(info=h,**g[k][1]) for k in focus},index=days)
def basic():
    baseline=flags()
    s=baseline[['M','S5','S6']]
    print('states latest',s.tail(1))
    print('510880',[(k,I[k][-1]) for k in I])
    c=baseline.loc['2017-08-31':]
    event=[]
    stress=[]
    for start in ref:
        v,wt=run(baseline,start,details=True)
        for k in focus:
            u=baseline[k].loc[v.index]
            z=wt[:,:,focus.index(k)]
            detail=pd.DataFrame(z,columns=['CY','CSI','510880','511260','cash','turnover'],index=v.index)
            if k in ['M','S5','S6']:save(detail,'positions_'+start+'_'+k)
            if start=='live' and k in ['M','S5','S6']:
                print(k,detail.iloc[-1].to_dict())
                cut=detail.loc['2018-03-30':'2018-10-18']
                print(cut['511260'].max(),cut['510880'].mean())
        for name,w in [('base',v),('fee30bp',run(baseline,start,fee=.003)),('delay1',run(baseline,start,lag=1)),('fullprice',run(flags(False),start)),('fee30_delay1',run(baseline,start,fee=.003,lag=1))]:
            m=stats(w)
            if name=='base':
                m['equity']=wt[:,:3].sum(1).mean(0)
                m['turnover']=wt[:,5].sum(0)/((v.index[-1]-v.index[0]).days/365.25)
                m['sells']=(baseline.loc[w.index].diff()==-1).sum()
                m['buys']=(baseline.loc[w.index].diff()==1).sum()
                m['end_on']=baseline.loc[w.index[-1]]
            m['sample']=start;m['scenario']=name;stress.append(m)
        # 包含上年最后一个交易日，首尾均为实际区间
        ann=v.groupby(v.index.year).tail(1).copy()
        ann.loc[v.index[0]]=v.iloc[0]
        ann=ann.sort_index().pct_change().iloc[1:];save(ann,'annual_'+start)
        rolling=[]
        for end in v.groupby(v.index.to_period('M')).tail(1).index:
            st=end-pd.DateOffset(years=3)
            if st<v.index[0]:continue
            m=stats(v.loc[st:end])
            m['end']=end
            m['pass']=(m.CAGR>=m.CAGR.M-.01)&(m.MDD>=m.MDD.M-.02)
            rolling.append(m)
        r=pd.concat(rolling)
        save(r,'rolling_'+start)
        print('3y',start,r.groupby(level=0)['pass'].agg(['sum','count','mean']).loc[['S5','S6','F','S4']])
    for k in focus:
        for j in np.flatnonzero(baseline[k].diff().fillna(0)):
            event.append([k,days[j-1],days[j],int(baseline[k].iloc[j]),I['x'][j-1],I['r'][j-1]])
    save(pd.DataFrame(event,columns=['code','signal','close','held','gap_in_pct','RSI14']).set_index('code'),'events')
    a=pd.concat(stress)
    save(a,'stress')
    print(a[a.index.isin(['M','S5','S6'])].round(5).to_string())
def local():
    sets=[]
    for key in ['S5','S6']:
        for param,tests in [('nd',[225,275]),('nr',[12,16]),('lo',[-3,-2]),('cold',[28,32]),('hi',[5,7]),('trail',[1.5,2.5])]:
            if param=='trail' and key=='S5':continue
            for value in tests:
                a=g[key][1].copy()
                if param in ['nd','nr']:a['info']=indicators(**{param:value})
                else:a[param]=value
                sets.append((key+'_'+param+'_'+str(value),signal(**a)))
    fs=pd.DataFrame(dict(sets),index=days)
    fs.insert(0,'M',signal(filter=True))
    out=summarize(fs)[0]
    save(out,'local')
    print(out.round(4).to_string())
if __name__=='__main__':basic();local()
