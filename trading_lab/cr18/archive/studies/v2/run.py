from pathlib import Path
import numpy as np,pandas as pd
H=Path(__file__).resolve().parent
df=pd.read_csv(H/'series.csv',index_col=0,parse_dates=True)
start=pd.read_csv(H/'start.csv',index_col=0)
M={'国债':(1.,0.,0.),'短融':(0.,1.,0.),'银华':(0.,0.,1.),'短融50银华50':(0.,.5,.5),'国债20银华80':(.2,0.,.8),'国债20短融40银华40':(.2,.4,.4),'国债50银华50':(.5,0.,.5),'国债20短融80':(.2,.8,0.)}
def export(tb,name):
 tb.to_csv(H/(name+'.csv'),encoding='utf-8-sig',float_format='%.10f')
def sim(dt='2020-09-30',rates=(.001,.001,.001)):
 a=df.loc[dt:]
 idx=a.index
 z=a.iloc[:,:6].pct_change(fill_method=None).fillna(0).values+1.
 flag=a.S5.to_numpy(int);goal=a[['CY_goal','HL_goal']].to_numpy()
 keys=[k for k,l in M.items() if dt=='2020-09-30' or not l[1]]
 m=np.array([M[k] for k in keys])
 fees=np.array([.001,.001,.001,*rates,0.])
 q=start.loc[dt].values
 x=np.zeros((len(m),7))
 x[:,:3]=q[:3];x[:,3:6]=q[3]*m;x[:,6]=q[4]
 data=np.empty((len(a),len(m),7));data[0]=x
 for j,d in enumerate(idx[1:],1):
    x[:,:6]*=z[j]
    if np.isfinite(goal[j,0]):
        CY,HL=goal[j]
        t=np.zeros_like(x)
        t[:,0]=CY;t[:,6]=max(0,1-CY-HL)
        if flag[j]:t[:,2]=HL
        else:t[:,3:6]=HL*m
        gross=x.sum(axis=1)
        cost=np.abs(t*gross[:,None]-x)@fees
        x=t*(gross-cost)[:,None]
    elif flag[j]!=flag[j-1]:
        if flag[j]:
            x[:,2]=(x[:,3:6]@(1-fees[3:6]))/(1+fees[2])
            x[:,3:6]=0
        else:
            net=x[:,2]*(1-fees[2])/(1+m@fees[3:6])
            x[:,2]=0
            x[:,3:6]=net[:,None]*m
    if d==pd.Timestamp('2017-08-24') and not flag[j] and not flag[j-1]:x[:,3]*=(1-fees[3])/(1+fees[3])
    data[j]=x
 v=pd.DataFrame(data.sum(axis=2),index=idx,columns=keys)
 weights=data/data.sum(axis=2)[:,:,None]
 assert abs(weights.sum(axis=2)-1).max()<1e-9 and data.min()>-1e-9
 if rates[0]==.001:np.testing.assert_allclose(v['国债'],a['check'+dt[:4]],atol=1e-8,rtol=1e-8)
 return v,weights
def stats(v):
 v=v/v.iloc[0];yr=(v.index[-1]-v.index[0]).days/365.25
 dd=v/v.cummax()-1
 low=dd.idxmin()
 top=[v[k].loc[:low[k]].idxmax() for k in v]
 return pd.DataFrame({'年化收益':v.iloc[-1]**(1/yr)-1,'相对国债年化差':v.iloc[-1]**(1/yr)-v.iloc[-1,0]**(1/yr),'最大回撤':dd.min(),'年化波动':v.pct_change().std()*242**.5,'累计收益':v.iloc[-1]-1,'高点':top,'低点':low,'最差20日':v.pct_change(20).min(),'最差单日':v.pct_change().min()})
def periods(v,begin,end):
 p=df.loc[begin:end]
 q=v.loc[begin:end]
 u=q.iloc[-1]/q.iloc[0]-1
 r=p[['511260','511360','511880']].iloc[-1]/p[['511260','511360','511880']].iloc[0]-1
 sr=pd.concat([pd.Series({'开始':p.index[0].strftime('%Y-%m-%d'),'结束':p.index[-1].strftime('%Y-%m-%d'),'十年期收益率变动bp':(p.CN10.iloc[-1]-p.CN10.iloc[0])*100}),r,u])
 return sr
def outputs():
 for dt in ['2013-04-18','2017-08-31','2020-09-30']:
    v,w=sim(dt);st=stats(v);print(dt,st.round(6).to_string())
    print('avg def fraction',w[:,0,3].mean(),'held',sum(w[:,0,3]>0))
    export(st,'回测'+dt[:4])
    a=v.copy()
    a['基准防守仓']=w[:,0,3];a['基准创业板仓']=w[:,0,0]
    a['基准上证红利仓']=w[:,0,2];a['基准现金仓']=w[:,0,6]
    a['十年国债到期收益率%']=df.CN10
    export(a,'净值'+dt[:4])
    if dt=='2013-04-18':
        ext=pd.DataFrame([periods(v,a,b) for a,b in [('2013-06-28','2013-12-31'),('2016-09-30','2017-12-29'),('2016-12-30','2017-12-29'),('2020-04-30','2020-11-30')]])
        print(ext.to_string(index=False));export(ext,'延伸上行期')
    if dt!='2020-09-30':continue
    p=df.loc[dt:]
    st2=stats(p[['511260','511360','511880']])
    print(st2.to_string());export(st2,'防守基金')
    on=w[:,0,3]>0
    froms=np.where(on & ~np.r_[False,on[:-1]])[0]
    tos=np.where(~on & np.r_[False,on[:-1]])[0]
    e=pd.DataFrame([periods(v,p.index[i],p.index[j]) for i,j in zip(froms,np.r_[tos,len(p)-1])])
    e['完整防守期']=['左端截断']+['完整']*(len(e)-2)+['仍持有']
    e['短融超额']=e['短融']-e['国债'];e['银华超额']=e['银华']-e['国债']
    export(e,'各次防守期')
    ee=e[e['完整防守期']=='完整']
    for c in [ee['十年期收益率变动bp']>0,ee['十年期收益率变动bp']<=0]:
      print('完整防守期',c.sum(),(ee[c][['短融超额','银华超额']]>0).sum().to_dict(),ee[c][['短融超额','银华超额']].mean().to_dict())
    shock=pd.DataFrame.from_dict(M,orient='index',columns=['国债比例','短融比例','银华比例'])
    shock['当前组合中的防守占比']=w[-1,0,3]
    shock['国债和短融对组合的久期贡献']=shock['当前组合中的防守占比']*(shock['国债比例']*7.56+shock['短融比例']*.33)
    for bp in [-50,-25,25,50,100]:shock[str(bp)+'bp对组合影响']=-shock['国债和短融对组合的久期贡献']*bp/1e4
    export(shock,'仅计两只债券ETF的利率冲击')
    yends=list(p.groupby(p.index.year).tail(1).index)
    annual=pd.DataFrame([periods(v,a,b) for a,b in zip([p.index[0]]+yends,yends)])
    print(annual.round(5).to_string(index=False));export(annual,'分年')
    qends=[p.index[0]]+list(p.groupby(p.index.to_period('Q')).tail(1).index[1:-1])
    tt=pd.DataFrame([periods(v,a,b) for a,b in zip(qends,qends[1:])])
    tt['短融超额']=tt['短融']-tt['国债'];tt['银华超额']=tt['银华']-tt['国债']
    export(tt,'完整季度')
    print(tt[tt['十年期收益率变动bp']>0].iloc[:,:9].round(5).to_string(index=False))
    for cond in (tt['十年期收益率变动bp']>0,tt['十年期收益率变动bp']<=0,tt['十年期收益率变动bp']>=10):
      print('n',sum(cond),'wins', (tt[cond][['短融超额','银华超额']]>0).sum().values)
      print(tt[cond].iloc[:,2:].mean().round(6).to_dict())
    e=pd.DataFrame([periods(v,a,b) for a,b in [('2022-01-28','2026-12-25'),('2024-03-18','2024-09-13'),('2025-02-06','2025-03-18'),('2025-06-30','2025-09-30'),('2025-12-25','2026-12-25'),('2026-08-19','2026-12-25'),('2026-11-30','2026-12-25')]])
    export(e,'各时间段');print(e.to_string(index=False))
    for label,rates in [('防守零交易费',(0,0,0)),('仅银华免佣',(.001,.001,0)),('防守费万一',(.0001,)*3)]:
        sc=stats(sim(dt,rates)[0]);export(sc,label);print(label,sc.年化收益.round(6).to_dict())
    print('2022 onward',stats(v.loc['2022-01-28':]).round(5))
    print('2025 onward',stats(v.loc['2024-12-31':]).round(5))
    print('sell last', p.index[p.S5.diff()==-1][-1])
if __name__=='__main__':outputs()
