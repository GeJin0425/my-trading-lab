from episodes import *
rows=[]
for period,base in [('2010','2010-06'),('2012','2011-12'),('2013','2013-02'),('2017','2017-08')]:
    low=m.R<.35
    first=low & ~low.shift(fill_value=False)
    initial=low&~low.where(m.index>=pd.Timestamp(base),False).shift(fill_value=False)
    for n in [1,3,6,12,24]:
        end=m['exec'].shift(-n)
        for k,t in [('low',low),('first',first),('truncated',initial),('other',~low)]:
            sub=m.loc[t&end.notna()&(m.index>=pd.Timestamp(base))]
            obs=[]
            for d,r in sub.iterrows():
                s=r['exec'];e=end[d]
                x=detail(s,e)
                x.update(period=period,category=k,horizon=n,signal=d,start=s,end=e,contains_rally=s<pd.Timestamp('2024-10-08')<=e)
                obs.append(x)
            rows.extend(obs)
            if len(obs) and k!='truncated' and period in ['2010','2012']:
                z=pd.DataFrame(obs)
                print(period,n,k,len(obs),int((z.gap>0).sum()),round(z.gap.mean(),5),round(z.gap.median(),5),round(z.loc[~z.contains_rally,'gap'].mean(),5))
events=pd.DataFrame(rows)
events.to_csv(here/'holding_windows.csv',index=False)
print(events.query("category=='first' and period=='2010'").pivot(index='signal',columns='horizon',values='gap').round(5))
for a,b in [('2024-02-01','2024-09-02'),('2024-02-01','2024-09-23'),('2024-09-23','2024-10-08'),('2011-02-01','2012-01-04')]:
 print(a,b,{k:round(v,6) for k,v in detail(a,b).items()})
