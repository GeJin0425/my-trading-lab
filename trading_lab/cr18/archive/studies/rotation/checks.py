from rotation import *
import itertools
def cold(signal,at):
    adj=signal.copy()
    adj[days < pd.Timestamp(at)]=np.nan
    return adj
def one_episode(cut):
    stat=[]
    for name,cond in [('low',ratio<.35),('high',ratio>.70)]:
        idx=ratio.loc[cond].index.to_series()
        idx=idx.groupby(idx.diff().dt.days.gt(cut).cumsum())
        for key,span in idx:
            a=span.iloc[0]
            b=days[days.get_loc(a)+1]
            row={'side':name,'start':a.date(),'end':span.iloc[-1].date(),'n':len(span),'entry':b.date(),'R':ratio.loc[a]}
            for m in [3,6,12,24,36]:
                end=b + pd.DateOffset(months=m)
                if end>days[-1]:continue
                end=days[days.searchsorted(end)]
                out=total.loc[end]/total.loc[b]-1
                row.update({f'{m}cy':out.CYTR,f'{m}hl':out.HLTR,f'{m}gap':out.CYTR-out.HLTR})
            stat.append(row)
    return pd.DataFrame(stat)
if __name__=='__main__':
    df=one_episode(365)
    df.to_csv(root/'episodes.csv',float_format='%.6f',index=False)
    print('events',df.round(4).to_string());print('alternative',one_episode(180).round(4).to_string())
    main=models()
    results={k:run(*args) for k,args in main.items()}
    print('latest',ratio.iloc[-1],.35/ratio.iloc[-1]-1,relative.iloc[-1],relative.rank(pct=True).iloc[-1],ratio['2015'].max())
    print('first 3y',relative.loc[mi].rolling(36).rank(pct=True).tail(6),ratio.loc[mi].tail(6))
    print('last120vol',total.pct_change().iloc[-120:].std()*242**.5, 'weight',risk()[me[-1]], 'latest',results['VolTilt'].iloc[-1])
    print('ratio to 6m',ratio.iloc[-1]/ratio.loc['2026-06-30']-1)
    for name in ['50','Hold','Tilt','Flat','InvVol','VolTilt','35','HL','CY']:
        v=results[name].nav
        ddown=v/v.cummax()-1
        peak=v.loc[:ddown.idxmin()].idxmax()
        print(name,peak,ddown.idxmin(),v[(v.index>ddown.idxmin())&(v>=v[peak])].first_valid_index(),metrics(results[name]))
    print('split')
    for r in ['Hold','Tilt','VolTilt','InvVol','Flat','50','35']:
        print(r,[(a,b,round(metrics(results[r],a,b)['ann']*100,2)) for a,b in [(None,'2015-12-31'),('2015-12-31','2020-12-31'),('2020-12-31',None),(None,'2019-12-31'),('2019-12-31',None),(None,'2025-12-31')]])
    groups=['Hold','Flat','Tilt','InvVol','VolTilt','50','CY','HL']
    print('costs')
    ck=[]
    for fee,lg in [(.0003,1),(.001,1),(.003,1),(.001,2),(.001,5)]:
        for k in groups:
            ck.append(dict(fee=fee,lag=lg,strategy=k,**metrics(run(*main[k],fee=fee,lag=lg))))
    pd.DataFrame(ck).to_csv(root/'trading.csv',index=False,float_format='%.7f')
    frames=[]
    for lo,hi in itertools.product([.30,.325,.35,.375,.40],[.60,.65,.70,.75,.80]):
        for s,m in [('Hold',threshold(lo,hi)),('Flat',threshold(lo,hi,'M','balanced')),('Tilt',threshold(lo,hi,'M','balanced',.2)),('VolTilt',combo(lo,hi))]:
            v=run(m)
            a=metrics(v)
            a['ann2019']=metrics(v,None,'2019-12-31')['ann']
            a['ann2020plus']=metrics(v,'2019-12-31')['ann']
            frames.append(dict(strategy=s,lo=lo,hi=hi,**a))
    test=pd.DataFrame(frames)
    test.to_csv(root/'sensitivity.csv',index=False,float_format='%.7f')
    for name,g in test.groupby('strategy'):
        print(name)
        print((g.pivot(index='lo',columns='hi',values='ann')*100).round(2))
        print((g.pivot(index='lo',columns='hi',values='mdd')*100).round(2))
    print('investible')
    allrows=[]
    for a,cols in [('2019-12-31',['159915','515080']),('2019-12-31',['159915','515180']),('2011-12-30',['159915','161907']),('2019-12-31',['CYTR','HLTR'])]:
        for k in groups:
            v=run(cold(main[k][0],a), *(main[k][1:]),returns=data[cols].loc[a:].reindex(days))
            allrows.append(dict(series='+'.join(cols),since=a,strategy=k,**metrics(v,a)))
    t=pd.DataFrame(allrows);print(t.iloc[:,:8].round(4).to_string());t.to_csv(root/'funds.csv',index=False,float_format='%.7f')
    print('pre 2021 upper stats')
    print(ratio.loc[:'2020'].max(),ratio.loc[:'2020'].idxmax(),ratio['2015'].max(),ratio['2015'].idxmax())
    for k in ['Mom','MA','InvVol','Rev','VolTilt','Tilt','Flat','Hold','50']:
        d=results[k].nav.loc[mi];e=results['50'].nav.loc[mi]
        print(k, [(i,((d.pct_change(i)-e.pct_change(i)).dropna()>1e-9).mean(),(d.pct_change(i)-e.pct_change(i)).min()) for i in [12,36,60]])
