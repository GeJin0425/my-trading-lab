"""在原先的比值和波动率规则外测试宽度增量。默认先只运行早期筛选。"""
from rotation import *
import itertools
start='2011-12-30'
cut='2019-12-31'
end='2026-12-25'
freq=242
breadth=pd.read_csv(root/'breadth.csv',parse_dates=['Date'],index_col='Date')
bw=breadth.reindex(mi)
style=['base','trend','reverse','change','smooth','confirm']
timing=['full','weak','fall','hot','tail','vol']
baseID='base_full'
names={'base':'原配比','trend':'跟随宽度差','reverse':'逆向宽度差','change':'跟随宽度差变化','smooth':'跟随三月平均宽度差','confirm':'宽度变化确认','full':'满仓','weak':'低宽度减仓','fall':'偏弱且下降减仓','hot':'高宽度减仓','tail':'两端减仓','vol':'波动率控仓'}
def title(k):
    a,b=k.split('_')
    return names[a]+' · '+names[b]
def signals(l='200',red='hl',size=.5,cap=.15,period=3,depth=.5,bump=0,target=.18):
    cy=bw['cy'+str(l)];hl=bw[red+str(l)]
    diff=cy-hl
    ch=diff.diff(period)
    av=(cy+hl)*.5
    z=pd.Series(combo()[me,0],index=mi)
    r0=pd.Series(risk()[me,0],index=mi)
    result={}
    for k,delta in [('base',diff*0),('trend',diff),('reverse',-diff),('change',ch),('smooth',diff.rolling(period).mean())]:
        result[k]=(z+(delta*size).clip(-cap,cap).fillna(0)).clip(0,1)
    result['confirm']=z.where(ch.isna()|((z-r0)*ch>0),r0)
    expo={'full':av*0+1,'weak':1-depth*(av<.3+bump),'fall':1-depth*((av<.5+bump)&(av.diff(period)<0)),'hot':1-depth*(av>.8+bump),'tail':1-depth*((av<.2-bump)|(av>.8+bump))}
    ret=total.pct_change()
    v=ret.rolling(60).var().loc[mi]
    cov=ret.CYTR.rolling(60).cov(ret.HLTR).loc[mi]
    sig={}
    for k,a in result.items():
        vol=np.sqrt((a*a*v.CYTR+(1-a)**2*v.HLTR+2*a*(1-a)*cov)*freq)
        expo['vol']=(target/vol).clip(0,1)
        for tag,e in expo.items():
            e=e.where(av.notna(),1)
            sig[k+'_'+tag]=month(a*e,(1-a)*e)
    assert np.allclose(sig['base_full'],combo(),equal_nan=True)
    return sig
def score(x,a=start,b=end):
    d=metrics(x,a,b)
    d['calmar']=d['ann']/abs(d['mdd'])
    d['equity']=d['cy']+d['hl']
    return d
def stats(ports,a=start,b=end):
    t=pd.DataFrame({k:score(v,a,b) for k,v in ports.items()}).T
    t.index.name='rule'
    for c in t.columns:
        if c not in ['peak','trough']:t[c]=pd.to_numeric(t[c])
    t['gain']=t['ann']-t.loc[baseID,'ann'];t['lessDD']=t.mdd-t.loc[baseID,'mdd']
    t['both']=(t.gain>1e-9)&(t.lessDD>1e-9)
    return t
def winner(t):
    eligible=t.loc[(t.gain>=-1e-9)&(t.lessDD>=-1e-9)]
    return eligible.sort_values('calmar',ascending=False,kind='stable').index[0]
def alloc(sig,**args):return {k:run(s,**args) for k,s in sig.items()}
def previous(y):
    return days[days.year==y-1][-1]
def walk(sig,ports,yrs=5):
    a=combo().copy();record=[]
    for y in range(2020,2027):
        s=previous(y-yrs);e=previous(y)
        t=stats(ports,s,e)
        k=winner(t)
        mask=(days>=e)&(days<=(previous(y+1) if y<2026 else days[-1]))
        a[mask]=sig[k][mask]
        record.append({'year':y,'selection':k,'training_start':s,'training_end':e,'trainCalmar':t.loc[k,'calmar']})
    return a,pd.DataFrame(record)
def checks():
    assert len(breadth)==181 and breadth.index[-1]==days[-1] and breadth.index[0]==pd.Timestamp(start)
    assert not breadth.isna().any().any()
    assert breadth.cyN.min()>=60 and breadth.hlN.min()>=70
if __name__=='__main__':
    checks()
    sig=signals()
    t=stats(alloc(sig),start,cut)
    win=winner(t)
    t.to_csv(root/'early.csv',float_format='%.8f')
    (root/'early-pick.txt').write_text(win+'\n')
    print(t.sort_values('calmar',ascending=False)[['ann','mdd','vol','calmar','equity','both']].round(4).to_string())
    print('winner',win,'full',winner(t[t.index.str.endswith('_full')]))
