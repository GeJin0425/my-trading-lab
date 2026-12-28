from rotation import *
rows=[]
for size in [0,.1,.2,.3]:
 for k in [60,120,240]:
    v=run(combo(size=size,k=k))
    rows.append(dict(test='volatility',window=k,tilt=size,**metrics(v),early=metrics(v,None,'2019-12-31')['ann'],late=metrics(v,'2019-12-31')['ann']))
for name,a,b in [('noTilt',0,10),('lowOnly',.35,10),('highOnly',0,.7),('both',.35,.7)]:
    for typ,x in [('eq',threshold(a,b,'M','balanced',.2)),('vol',combo(a,b))]:
        v=run(x)
        rows.append(dict(test=typ+'_'+name,window=120,tilt=.2,**metrics(v),early=metrics(v,None,'2019-12-31')['ann'],late=metrics(v,'2019-12-31')['ann']))
for name, w in [('mom03',mom(3)),('mom06',mom(6)),('mom12',mom(12)),('rank36',rev(36)),('rank60',rev(60)),('rank84',rev(84))]:
    v=run(w)
    rows.append(dict(test=name,**metrics(v,'2017-12-29'),late=metrics(v,'2019-12-31')['ann']))
for name in ['50','VolTilt','Tilt','InvVol']:
    v=run(*models()[name])
    rows.append(dict(test=name,**metrics(v,'2017-12-29'),late=metrics(v,'2019-12-31')['ann']))
t=pd.DataFrame(rows)
print(t.round(4).to_string())
t.to_csv(root/'robustness.csv',index=False,float_format='%.7f')
