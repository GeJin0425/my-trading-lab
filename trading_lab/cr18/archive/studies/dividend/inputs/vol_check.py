"""创业板指与中证红利，替换基础权重，保留原版价格比、宽度和波动率目标。

归档复算使用脚本所在目录的四份输入。仅依赖 pandas、numpy。生成的 CSV 在脚本所在目录。
输入 series.csv、breadth.csv、daily_nav.csv、targets.csv。
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

OUT=Path(__file__).resolve().parent
DIR=Path(sys.argv[1]) if len(sys.argv)>1 else OUT
read=lambda f: pd.read_csv(DIR/f,parse_dates=['Date'],index_col='Date')
x=read('series.csv')
width=read('breadth.csv')
reference=read('daily_nav.csv')
goal=read('targets.csv')
idx=x.index
assert idx.is_monotonic_increasing and idx.is_unique and width.index.is_unique
P=x[['CYTR','HLTR']].to_numpy()
assert (P>0).all()
r=P[1:]/P[:-1]-1
ratio=(x.CY/x.HL).to_numpy()
decision=np.r_[np.flatnonzero(idx[:-1].month!=idx[1:].month),len(idx)-1]
signal_days=idx[decision]
assert signal_days[-1]==pd.Timestamp('2026-12-25')
wide=(width.cy200-width.hl200).reindex(signal_days)
offset=(wide.rolling(3).mean()/2).clip(-.15,.15).fillna(0)
# 每天的120日样本标准差。两年用484个交易日，包含当日，预热阶段逐日扩张。
v=pd.DataFrame(r).rolling(120).std(ddof=1).to_numpy()
labels={'A':'逆波动率','B':'等权和逆波动率各半','C':'逆波动率开平方','D':'等权',
        'E':'各自相对波动率取倒数','F':'绝对与相对波动率的几何均值取倒数','G':'逆波动率基础权重限制在40%至60%'}
def compute_targets(window=484):
    med=pd.DataFrame(v).rolling(window,min_periods=1).median().to_numpy()
    targets=[]
    for month,i in enumerate(decision):
        if i<120: continue
        sa,sb=v[i-1]; mia,mib=med[i-1]; ra,rb=sa/mia,sb/mib
        iv=sb/(sa+sb)
        bases=[iv,(iv+.5)/2, np.sqrt(sb)/(np.sqrt(sa)+np.sqrt(sb)),.5, rb/(ra+rb),
               np.sqrt(sb*rb)/(np.sqrt(sb*rb)+np.sqrt(sa*ra)),np.clip(iv,.4,.6)]
        tilt=.2 if ratio[i]<.35 else (-.2 if ratio[i]>.7 else 0)
        for key,base in zip(labels,bases):
            weight=np.clip(np.clip(base+tilt,0,1)+offset.iloc[month],0,1)
            port=r[i-60:i]@np.array([weight,1-weight])
            vol=np.std(port,ddof=1)*np.sqrt(242)
            exposure=min(1.,.18/vol) if pd.notna(wide.iloc[month]) else 1.
            targets.append([idx[i], idx[i+1] if i+1<len(idx) else pd.NaT,key,base,tilt,offset.iloc[month],weight,vol,exposure,
                              weight*exposure,(1-weight)*exposure,1-exposure])
    return pd.DataFrame(targets,columns='Date execution rule base_chi tilt breadth_shift w vol60 stock cy_weight hl_weight cash'.split())
def run(t,fee=.001,lag=1,price=P):
    # 逐日盯市。按上次调仓后的份额计算，每次调仓扣买、卖双方的单边费率。
    plan={idx.get_loc(a.Date)+lag:(a.cy_weight,a.hl_weight) for a in t.itertuples() if pd.notna(a.execution)}
    ca,cb=.5/price[0,0],.5/price[0,1]
    cash=0.
    res=[]
    for i,(pa,pb) in enumerate(price):
        va,vb=ca*pa,cb*pb
        nav=va+vb+cash
        trades=0.
        if i in plan:
            a,b=plan[i]
            trades=abs(va/nav-a)+abs(vb/nav-b)
            nav*=1.-trades*fee
            va,vb=nav*a,nav*b
            ca,cb=va/pa,vb/pb
            cash=max(0.,nav-va-vb)
        res.append((nav,va/nav,vb/nav,trades))
    return pd.DataFrame(res,index=idx,columns=['nav','cy','hl','trade'])
def summary(rule,t,p,first,last,stage):
    s=p.loc[first:last]
    days=(s.index[-1]-s.index[0]).days
    years=days/365.25
    growth=s.nav.iloc[-1]/s.nav.iloc[0]
    ann=growth**(1./years)-1
    dd=s.nav/s.nav.cummax()-1
    tr=dd.idxmin()
    peak=s.loc[:tr].nav.idxmax()
    stock=s.cy+s.hl
    month=t[(t.Date>=s.index[0]) & (t.Date<s.index[-1])]
    return dict(rule=rule,label=labels[rule],stage=stage,first=s.index[0],last=s.index[-1],growth=growth,
                ann=ann,mdd=dd.min(),peak=peak,trough=tr,calmar=ann/abs(dd.min()),
                vol=s.nav.pct_change().std()*np.sqrt(242.),turn=s.trade.iloc[1:].sum()/years,
                cy=s.cy.mean(),hl=s.hl.mean(),cash=(1-stock).mean(),within_cy=(s.cy/stock).mean(),
                hl_gt_cy=(s.hl>s.cy).mean(),base_cy=month.base_chi.mean(),min_cy=month.w.min(),max_cy=month.w.max(),
                months=len(month),hl_ge_70=int((month.w<=.3).sum()),cy_ge_70=int((month.w>=.7).sum()))
def all_results(t,**kw):
    out=[];nav=pd.DataFrame(index=reference.index)
    for k in labels:
        target=t[t.rule==k]
        port=run(target,**kw)
        nav[k]=port.nav.reindex(nav.index)/port.nav.loc[nav.index[0]]
        for st,b,e in [('all','2011-12-30',idx[-1]),('2016+','2015-12-31',idx[-1]),('2020+','2019-12-31',idx[-1]),
            ('before2020','2011-12-30','2019-12-31'),('to2025','2011-12-30','2025-12-31'),
            ('2016..2025','2015-12-31','2025-12-31'),('2020..2025','2019-12-31','2025-12-31')]:
            out.append(summary(k,target,port,b,e,st))
    stats=pd.DataFrame(out)
    for f in ['ann','mdd','cy','hl','cash']:
        stats[f+'_vs_A']=stats[f]-stats.stage.map(stats[stats.rule=='A'].set_index('stage')[f])
    return stats,nav

if __name__=='__main__':
    t=compute_targets()
    stats,nav=all_results(t)
    dates=t[t.Date>=reference.index[0]].copy()
    actual=dates[dates.rule=='A'].set_index('Date')
    fields=['w','vol60','stock','cy_weight','hl_weight','cash']
    assert goal.index.equals(actual.index)
    nav_diff=(reference.smooth_vol-nav.A).abs().max()
    target_diff=(goal[fields]-actual[fields]).abs().max().max()
    print('max abs NAV error',nav_diff,'target error',target_diff)
    assert nav_diff<5.1e-9 and target_diff<5.1e-10
    for f,df in [('vol_summary.csv',stats),('vol_targets.csv',dates),('vol_nav.csv',nav.rename_axis('Date').reset_index())]:
        df.to_csv(OUT/f,index=False,float_format='%.10f')
    calendar=nav.groupby(nav.index.year).tail(1).pct_change().iloc[1:]
    calendar.to_csv(OUT/'vol_annual.csv',index_label='Date',float_format='%.10f')
    cases=[('original',stats),('cost30bp',all_results(t,fee=.003)[0]),('lag5',all_results(t,lag=5)[0])]
    for years in (1,3):
        s=all_results(compute_targets(years*242))[0]
        cases.append((f'history_{years}y',s[s.rule.isin(['E','F'])]))
    pd.concat([a.assign(test=k) for k,a in cases]).to_csv(OUT/'vol_sensitivity.csv',index=False,float_format='%.10f')
    print(stats[stats.stage.isin(['all','2016+','2020+'])].sort_values(['stage','rule'])[['stage','rule','ann','mdd','vol','cy','hl','cash','within_cy','hl_gt_cy','base_cy','hl_ge_70','cy_ge_70','turn']].round(5).to_string(index=False))
    print(dates.tail(14)[['Date','rule','base_chi','w','cy_weight','hl_weight','cash']].round(5).to_string(index=False))
