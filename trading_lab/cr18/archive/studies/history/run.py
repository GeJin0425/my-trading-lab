"""独立复算。依赖同目录下的快照数据、pandas 和 numpy。"""
from pathlib import Path
import pandas as pd,numpy as np,json,os
os.chdir(Path(__file__).resolve().parent)
read=lambda name:pd.read_csv(name,index_col=0,parse_dates=[0])
u=Path('.')
quotes=read(u/'inputs/series.csv')
idx=quotes.loc['2011-12-30':].index
T=read(u/'inputs/targets.csv').dropna(subset=['execution'])
T.index=pd.to_datetime(T.execution)
port=read(u/'inputs/daily_nav.csv').smooth_vol.loc[idx]
cal=quotes.index
px=read(u/'prices/qfq.csv')
p=read(u/'prices/px.csv')
bond=read(u/'bond/b.csv').close.reindex(cal)
mask=bond.loc['2017-08-24':].isna()
assert mask[mask].index.tolist()==[pd.Timestamp('2018-08-17')]
bond=bond.ffill()
etf_start=pd.Timestamp('2017-08-24')
hs=read(u/'inputs/CSI300.csv').H00300
w0=read(u/'result/daily_A_0.csv')
assert px.index.equals(cal)
rows=pd.read_csv('share_log.csv',names=['Date','amt'],parse_dates=[0],index_col=0).sort_index()
raw=pd.to_numeric(rows.amt,errors='coerce').dropna()/10000
raw=raw[~raw.index.duplicated(keep='last')]
proxy=read(u/'flow/sse.csv').shares
test=pd.concat([raw,proxy],axis=1).dropna()
print(len(test), 'overlap, max rel error %',((test.amt/test.shares-1).abs().max()*100))
shares=pd.concat([raw.loc[:'2020-12-17'],proxy]).reindex(cal)
flow=np.log(shares).diff(20)
z=(flow-flow.rolling(252).mean())/flow.rolling(252).std(ddof=0)
startz=z.first_valid_index()
print('start',shares.first_valid_index(),startz,'missing',shares.loc[shares.first_valid_index():].isna().sum())
intr=read(u/'result/indicators.csv')
np.testing.assert_allclose(z.loc[intr.index],intr.z,atol=1e-7)
def signal(start,filter=True,digits=True,lag=0,cl=False):
    c=px.qfq_close.round(3) if digits else px.qfq_close
    o=px.qfq_open.round(3) if digits else px.qfq_open
    ma=c.rolling(250).mean()
    ch=c.diff().fillna(0)
    r=100*ch.clip(lower=0).ewm(alpha=1/14).mean()/ch.abs().ewm(alpha=1/14).mean()
    dev=(c/ma-1)*100
    ok3=(ma>ma.shift(10))&(c>c.rolling(10).mean())
    flag=np.zeros(len(cal),int)
    log=[]
    held=False
    last=-1000
    for i in range(cal.get_loc(pd.Timestamp(start)),len(cal)-1):
        x,y=dev.iloc[i],r.iloc[i]
        if held:
            peak=max(peak,x)
            if (x>=16 or x>=4 and y>=75 or peak>=6 and x<peak-2.5 or
                 c.iloc[i]/cost>=1.045 and y<67.5<=r.iloc[i-1]):
                last=i+1
                held=False
                log.append([cal[i],cal[i+1],'sell',x,y,z.iloc[i-lag]])
        elif i-last>=12:
            hit=1 if x< -2.5 else 2 if x<1 and y<30 else 3 if 0<=x<=5 and ok3.iloc[i] else 0
            if hit and (hit==1 or not filter or z.iloc[i-lag]>=0):
                cost=(c if cl else o).iloc[i+1]
                held=True
                peak=x
                log.append([cal[i],cal[i+1],'buy'+str(hit),x,y,z.iloc[i-lag]])
        flag[i+1]=held
    return pd.Series(flag,index=cal),pd.DataFrame(log,columns=['signal','execution','action','gap','RSI14','z'])
# 主方案与对照共享每月的股票权重目标。停牌日只计前收，不得交易。
def initial(start):
    if start==idx[0]:
        # 根据上月已执行目标漂移至 2011 年末，从外层组合复算取得。
        out=read('init.csv')
        return out.iloc[0].values
    t=T.loc[:start].iloc[-1]
    x=np.array([t.cy_weight,t.hl_weight,0,0,t.cash])
    x[:2]*=(quotes.loc[start,['CYTR','HLTR']]/quotes.loc[t.name,['CYTR','HLTR']]).to_numpy()
    return x/x.sum()
def path(start,sig,defensive,frac=1.,fee=.001,lag=0):
    days=idx[idx>=start]
    state=sig.shift(lag).reindex(days).to_numpy()
    cp=pd.concat([quotes.CYTR,quotes.HLTR,p.tr,defensive],axis=1).reindex(days)
    cashonly=defensive.name=='CASH'
    assert np.isfinite(cp).all().all()
    change=cp.pct_change(fill_method=None).fillna(0).to_numpy()+1
    x=initial(start).copy()
    values=[[*x,1.,0]]
    schedule={i:(a.cy_weight,a.hl_weight) for i,a in T.iterrows()}
    for j,day in enumerate(days[1:],1):
        x[:4]*=change[j]
        on=state[j]
        turn=0.
        if day in schedule:
            a,h=schedule[day]; target=np.array([a,h*(1-frac),h*frac*on,h*frac*(1-on),max(0.,1-a-h)])
            k=3 if cashonly else 4
            turn=np.abs(target[:k]-x[:k]/x.sum()).sum()
            x=target*x.sum()*(1-fee*turn)
        elif on!=state[j-1]:
            old,new=(3,2) if on else (2,3)
            amount=x[old]*(1-fee*(old==2 or not cashonly))/(1+fee*(new==2 or not cashonly))
            turn=(x[old]*(old==2 or not cashonly)+amount*(new==2 or not cashonly))/x.sum()
            x[old]=0
            x[new]=amount
        if day==etf_start and defensive.name=='linked':
            assert day not in schedule and on==state[j-1]
            new=x[3]*(1-fee)/(1+fee)
            turn+=(new+x[3])/x.sum()
            x[3]=new
        assert x.min()>-1e-7
        if day==pd.Timestamp('2018-08-17') and not cashonly:assert turn==0
        values.append([*(x/x.sum()),x.sum(),turn])
    df=pd.DataFrame(values,index=days,columns=['CY','CSIdiv','SHdiv','Bond','Cash','nav','turn'])
    if cashonly:df['Cash']+=df.Bond;df['Bond']=0.
    if not frac and fee==.001:np.testing.assert_allclose(df.nav,port.loc[days]/port.loc[start],atol=2e-7)
    return df
def measure(df):
    v=df.nav
    time=(v.index[-1]-v.index[0]).days/365.25
    dd=v/v.cummax()-1
    return dict(start=v.index[0],end=v.index[-1],days=len(v),ann=(v.iloc[-1]/v.iloc[0])**(1/time)-1,dd=dd.min(),trough=dd.idxmin(),eq=df.iloc[:,:3].sum(axis=1).mean(),final=v.iloc[-1]/v.iloc[0])
def run():
    assert shares.loc[shares.first_valid_index():].notna().all() and startz==pd.Timestamp('2013-02-20')
    hist,events=signal(startz)
    orig,origlog=signal('2022-02-07')
    assert np.array_equal(orig.loc[w0.index],w0.signal)
    print('state differences after 2022 start',int((hist.loc[w0.index]!=orig.loc[w0.index]).sum()))
    simp,simplelog=signal(idx[0],filter=False)
    net=pd.Series(1.,index=cal,name='CASH')
    rows=[];cols=[];allout={}
    def add(name,start,flag,defensive):
        start=pd.Timestamp(start)
        for pct in (0,25,50,75,100):
            df=path(start,flag,defensive,pct/100)
            if name=='site' and pct in [0,25,50,100]:
                old=read(u/f'result/daily_A_{pct}.csv')
                np.testing.assert_allclose(df.nav,old.nav,atol=2e-7)
            if name=='simple' and pct in [25,50,100]:
                ref=read(u/'result/long_proxy_nav.csv')
                np.testing.assert_allclose(df.nav,ref['no_flow_rounded3_'+str(pct)],atol=2e-7)
            allout[(name,pct)]=df
            for phase,subset in [('all',df),('pre22',df.loc[:'2022-01-28']),('post22',df.loc['2022-01-28':])]:
                if len(subset)>1:rows.append(dict(mode=name,pct=pct,phase=phase,**measure(subset)))
        print(name,start,'on',int(flag.loc[start]),'sell count',int((flag.loc[start:].diff()==-1).sum()))
    add('site','2022-01-28',orig,bond)
    add('live','2017-08-31',hist,bond)
    add('simple',idx[0],simp,net)
    if startz<pd.Timestamp('2017-01-01'):
        add('cash',startz,hist,net)
        if Path('bond_index.csv').exists():
            tr=read('bond_index.csv').iloc[:,0]
            link=pd.concat([tr.loc[:etf_start],bond.loc[etf_start:].iloc[1:]*tr.loc[etf_start]/bond.loc[etf_start]]).rename('linked')
            add('index',pd.Timestamp('2013-03-07'),hist,link)
    for fee,lag,other in [(.003,0,'fee30'),(.001,1,'delay1'),(.001,0,'zlag1'),(.001,0,'fullprice'),(.001,0,'ownclose'),(.001,0,'noflow'),(.001,0,'fresh')]:
        fg=signal('2017-08-31' if other=='fresh' else startz,filter=other!='noflow',digits=other!='fullprice',lag=int(other=='zlag1'),cl=other=='ownclose')[0]
        for pct in [0,50,100]:
            df=path(pd.Timestamp('2017-08-31'),fg,bond,pct/100,fee,lag)
            rows.append(dict(mode=other,pct=pct,phase='stress',**measure(df)))
    monthly=hist.reindex(T.index).reindex(cal).ffill().fillna(0)
    for pct in [0,50,100]:
        df=path(pd.Timestamp('2017-08-31'),monthly,bond,pct/100)
        rows.append(dict(mode='monthly',pct=pct,phase='stress',**measure(df)))
    summary=pd.DataFrame(rows)
    summary.to_csv('summary.csv',index=False,float_format='%.10f')
    print(summary.query("pct in [0,50,100] and phase in ['all','pre22']")[['mode','pct','phase','ann','dd','eq','days']].round(4).to_string(index=False))
    events.to_csv('signals.csv',index=False)
    indicators=pd.DataFrame({'shares_yi':shares,'z':z,'held':hist,'initial22':orig,'no_flow':simp})
    indicators.to_csv('signals_daily.csv',float_format='%.10f')
    for (name,pct),df in allout.items():
        if pct==100:
            wide=df.copy()
            for f in [0,25,50,75]:
                wide['nav_'+str(f)]=allout[(name,f)].nav
            for code,price in [('HS300',hs),('CYTR',quotes.CYTR),('HLTR',quotes.HLTR)]:
                wide[code]=price.loc[df.index]/price.loc[df.index[0]]
            wide.to_csv(name+'_daily.csv',float_format='%.9f')
    return allout
if __name__=='__main__':run()
