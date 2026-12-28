"""上层资金分配模型。固定月度时点、S5、价格、费率，比较低位仓位及连续分配。"""
from pathlib import Path
import numpy as np, pandas as pd, os
os.chdir(Path(__file__).resolve().parent)
def read(name):return pd.read_csv('inputs/'+name+'.csv',parse_dates=[0],index_col=0)
def save(df,name,index=True):df.to_csv(name+'.csv',index=index,encoding='utf-8-sig',float_format='%.10f')
q=read('series')
obs=read('targets')
daily=q.index
dates=obs.index
regular=obs.execution.notna()
execs=pd.to_datetime(obs.loc[regular,'execution'])
x=q[['CYTR','HLTR']].pct_change()
x120=x.rolling(120).std().loc[dates]
inv=x120.HLTR/x120.sum(axis=1)
R=(q.CY/q.HL).loc[dates]
breadth=((obs.cy200-obs.hl200).rolling(3).mean().fillna(0)*.5).clip(-.15,.15)
cap=lambda x:x.clip(0,1)
def usual(r=R,vol=inv,width=breadth,lo=.35,hi=.70):
    return cap(cap(vol+.2*((r<lo)*1-(r>hi)*1))+width)
standard=usual()
np.testing.assert_allclose(standard,obs.w,atol=1e-8)
covs=x.rolling(60).cov().loc[dates].values.reshape(len(dates),2,2)*242
def exposure(w,voltarget=.18):
    v=np.column_stack([w,1-w])
    sig=np.sqrt(np.einsum('ij,ijk,ik->i',v,covs,v))
    return sig,np.minimum(1,voltarget/sig)
np.testing.assert_allclose(exposure(standard)[0],obs.vol60,atol=1e-7)
def grid():
    frames={}
    def add(code,name,w,free=False,group='诊断',target=.18):
        w=cap(w)
        sig,size=exposure(w,target)
        size=np.where(free,1.,size)
        frames[code]=pd.DataFrame(dict(code=code,name=name,group=group,R=R,inv=inv,spread_adjust=breadth,w=w,vol=sig,size=size,cy_weight=w*size,hl_weight=(1-w)*size,cash=1-size,execution=obs.execution))
    low=R<.35
    add('S5','当前五参数版',standard,group='基准')
    for pct in [40,60,80,100]:
        w=standard.mask(low,pct/100)
        add('L'+str(pct),'低位'+str(pct)+'%再控波',w,group='低位控波')
        add('D'+str(pct),'低位实配'+str(pct)+'%',w,low,group='低位实配')
    ramp=cap(1.4-2*R)
    add('LINE','连续比值',ramp,group='连续')
    add('LINEraw','连续比值不控波',ramp,True,group='连续')
    add('LINEw','连续比值加宽度',ramp+breadth,group='连续')
    add('LINEmild','连续比值加半宽度',ramp+.5*breadth,group='连续')
    add('MIX','原配比与连续各半',(standard+ramp)*.5,group='连续')
    add('MIXw','逆波动与连续各半加宽度',.5*(inv+ramp)+breadth,group='连续')
    add('NOinv','等权起步',usual(vol=inv*0+.5),group='波动')
    add('HALFinv','逆波动与等权各半',usual(vol=inv*.5+.25),group='波动')
    add('SQR','平方根逆波动',usual(vol=np.sqrt(inv)/(np.sqrt(inv)+np.sqrt(1-inv))),group='波动')
    add('NOw','取消宽度',usual(width=0),group='宽度')
    add('HALFw','宽度减半',usual(width=.5*breadth),group='宽度')
    add('LOWw','仅低位不扣宽度',usual(width=breadth.mask(low,breadth.clip(lower=0))),group='宽度')
    add('LOWmild','仅低位宽度减半',usual(width=breadth.mask(low,.5*breadth)),group='宽度')
    add('NOr','去比值',cap(inv+breadth))
    add('INV','只用逆波动率',inv)
    add('EQ','固定各半再控波',0*inv+.5)
    add('NOCAP','取消总控波',standard,True)
    add('ALL','极值全切再控波',standard.mask(low,1).mask(R>.7,0))
    add('BIN','极值全切并持有至反向',pd.Series(np.select([low,R>.70],[1.,0.],np.nan),index=dates).ffill(),True)
    for tr in [False,True]:
        ratio=(q.CYTR/q.HLTR if tr else q.CY/q.HL)
        # 分位数基于近1210个交易日，观察数不足时保持原配置
        p=ratio.rolling(1210).rank(pct=True).reindex(dates)
        add('QTR' if tr else 'Qprice',('全收益' if tr else '价格')+'比值5年分位',cap(inv+(.5-p)*.4+breadth).fillna(standard),group='分位')
    return frames
A=grid()
if __name__=='__main__':
    df=pd.concat(A.values())
    save(df[df.execution.notna()][['execution','code','cy_weight','hl_weight','cash']],'weights',False)
    save(df,'targets_all')
    print('number of prescriptions',len(A))
    print('R<.35 counts',sum((R<.35)&(dates>'2017-08-31')))
    print(A['S5'].tail(3))
