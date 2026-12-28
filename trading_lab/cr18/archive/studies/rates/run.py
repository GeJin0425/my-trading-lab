"""读取历史收盘总回报序列、外层执行日目标、原策略已执行的股债状态。"""
import pandas as pd, numpy as np
from pathlib import Path
import os
os.chdir(Path(__file__).resolve().parent)
read=lambda f:pd.read_csv(f+'.csv',index_col=0,parse_dates=[0])
p=read('inputs')
initial=read('start')
def save(a,name):a.to_csv(name+'.csv',encoding='utf-8-sig',float_format='%.9f')
s='2020-09-30'
def test(start,equity,mix,cost=.001):
    a,h0,h,b,cash=initial.loc[start]
    mix=np.array(mix,dtype=float)
    assert abs(mix.sum()-1)<1e-10
    x=np.array([a,h0,h,*(b*mix),cash])
    q=p.loc[start:]
    rates=q[['CYTR','HLTR',equity,'511260','511360','511880']].pct_change(fill_method=None).to_numpy()
    fees=np.array([.001,.001,.001,cost,cost,cost,0.,0.])
    flag=q.on.to_numpy()
    targets=q[['cy','hl']].to_numpy()
    vals=[]
    for i,d in enumerate(q.index):
        if i:
            assert np.isfinite(rates[i][x[:6]>0]).all()
            x[:6]*=1+np.nan_to_num(rates[i])
            w,h=targets[i]
            if np.isfinite(w):
                t=np.array([w,0,h*flag[i],*(h*(1-flag[i])*mix),max(0,1-w-h)])
                x=t*(x.sum()-np.abs(t*x.sum()-x)@fees)
            elif flag[i]!=flag[i-1]:
                t=np.r_[float(flag[i]),(1-flag[i])*mix]
                x[2:7]=t*(x[2:7]@(1-fees[2:7]))/(1+t@fees[2:7])
            if d==pd.Timestamp('2017-08-24'):
                x[3]*=(1-cost)/(1+cost)
        vals.append([x.sum(),*list(x/x.sum())])
    return pd.DataFrame(vals,index=q.index,columns=['nav','创业板','起始中证红利','红利','国债','短融','银华','防守现金','外层现金'])
def metrics(v):
    dd=v/v.cummax()-1
    return [(v.iloc[-1]/v.iloc[0])**(365.25/(v.index[-1]-v.index[0]).days)-1,dd.min(),v.loc[:dd.idxmin()].idxmax().date(),dd.idxmin().date(),v.pct_change().std()*np.sqrt(242),v.iloc[-1]/v.iloc[0]-1]
def table(df):return pd.DataFrame({k:metrics(v) for k,v in df.items()},index=['年化收益','最大回撤','峰值日','谷底日','波动率','累计收益']).T
mixes={'国债':[1,0,0,0],'短融':[0,1,0,0],'银华':[0,0,1,0],'零息现金':[0,0,0,1],'短融50银华50':[0,.5,.5,0],'国债20银华80':[.2,0,.8,0],'国债20短融40银华40':[.2,.4,.4,0]}
for start in ['2013-04-18','2017-08-31',s]:
    early=start!=s
    rows={}
    for e in (['510880','HLTR'] if early else ['510880','515180','HLTR']):
        for name,m in mixes.items():
            if early and m[1]>0:continue
            r=test(start,e,m)
            rows[e+'_'+name]=r.nav
            if e=='510880' and name=='国债':
                ref=p.base if start[:4]=='2013' else p.live
                np.testing.assert_allclose(r.nav,ref.loc[start:]/ref.loc[start],atol=2e-7)
                save(r,'原方案权重'+start[:4])
    nav=pd.DataFrame(rows)
    nav[['沪深300全收益','创业板全收益','中证红利全收益']]=p.loc[start:,['CSI300','CYTR','HLTR']]/p.loc[start,['CSI300','CYTR','HLTR']]
    save(nav,'每日净值'+start[:4])
    save(table(nav),'组合汇总'+start[:4])
    print(table(nav).iloc[:(8 if early else 14),:].to_string())
assets=p.loc[s:,['511260','511360','511880']]
print(table(assets))
save(table(assets),'防守品种单独持有')
u=pd.concat([p.CN10.loc[s:],assets,nav],axis=1)
intervals=u.loc[:'2026-09-30'].groupby(u.loc[:'2026-09-30'].index.to_period('Q')).tail(1)
stats=intervals.pct_change().iloc[1:]
stats['CN10']=intervals.CN10.diff().iloc[1:]*100
stats.rename(columns={'CN10':'十年利率变动bp'},inplace=True)
save(stats,'完整季度')
print(stats[stats.iloc[:,0]>0].iloc[:,:7].round(5))
for crit in [0,10]:
 print(stats[stats.iloc[:,0]>crit].iloc[:,:7].mean().round(5))
for cost in [0,.001]:
 print(cost,pd.DataFrame({k:metrics(test(s,'510880',m,cost).nav)[:2] for k,m in mixes.items()}))
# 对照历史利率波动，区间起始和终止都取收盘
wide=pd.concat([p[['CN10','511260','511880','511360']],read('每日净值2013').iloc[:,[0,1,3]],read('每日净值2020')[['510880_短融']]],axis=1)
events=[]
for a,b in [('2013-06-28','2013-12-31'),('2016-09-30','2017-12-29'),('2016-12-30','2017-12-29'),('2020-03-31','2020-12-31'),('2020-04-30','2020-11-30'),('2024-12-31','2025-03-31'),('2025-06-30','2025-09-30')]:
    events.append([a,b,(p.CN10[b]-p.CN10[a])*100,*(wide.loc[b]/wide.loc[a]-1).iloc[1:]])
events=pd.DataFrame(events,columns=['起点','终点','十年收益率变动bp',*wide.columns[1:]]).set_index('起点')
print(events.round(5).to_string())
save(events,'利率上行实例')
full=wide.drop(columns=['511360','510880_短融'])
q=full.loc[:'2026-09-30']
q=q.groupby(q.index.to_period('Q')).tail(1)
m=q.pct_change().iloc[1:].rename(columns={'CN10':'收益率变动bp'})
m['收益率变动bp']=q.CN10.diff()*100
save(m,'长样本完整季度')
for cutoff in [0,10,20]:
    t=m.loc[m.iloc[:,0]>cutoff]
    print(cutoff,len(t),t.mean().round(5).tolist())
save(pd.DataFrame({k:metrics(test(s,'510880',m,0).nav) for k,m in mixes.items()},index=['年化收益','最大回撤','峰值日','谷底日','波动率','累计收益']).T,'防守工具交易费为零')
