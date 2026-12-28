"""对同一批样本中挑选胜者的影响做保守诊断。所有策略的月收益成对重抽样。"""
from run import *
base=signals.copy();r=(ix[ids[0]]/ix[ids[1]]).loc['2020-07-23':]
supp=read('全切换月末选择')
base=base.join(supp.loc[:,~supp.columns.isin(base.columns)])
for period in [100,110,120,122,132,142,181,200,220,241,243,250]:
    base['线性'+str(period)]=1-(r.rolling(period).rank()-1)/(period-1)
for b in [.1,.2,.25]:base['线性限幅'+str(b)]=base.HALF.clip(b,1-b)
base['半年一年平均']=(base.HALF+base.REV)*.5
base['半年四分档']=(base.HALF*4).round()/4
base['线性前一日']=1-(r.rolling(121).rank().shift(1)-1)/120
base['内部滞后']=base.BIN.shift(1,fill_value=.5)
assert base.notna().all().all()
nav=simulate(base)[0]
nav=nav.loc[:,~nav.round(9).T.duplicated().values]
save(stats(nav),'同区间规则池')
month=nav.groupby(nav.index.to_period('M')).tail(1).iloc[:-1]
returns=np.log(month).diff().iloc[1:]
rows=[]
for b in ['V2','CY50','SC50','EQ']:
    diff=returns.sub(returns[b],axis=0).drop(columns=b)
    obsmax=diff.mean().max()
    cen=(diff-diff.mean()).to_numpy()
    rng=np.random.default_rng(20261225)
    for size in [3,6,12]:
        mx=[]
        for _ in range(50):
            start=rng.integers(len(cen),size=(200,int(np.ceil(len(cen)/size))))
            ids=((start[:,:,None]+np.arange(size))%len(cen)).reshape(200,-1)[:,:len(cen)]
            mx.extend(cen[ids].mean(axis=1).max(axis=1))
        mx=np.array(mx)
        rows.append(dict(参照=b,月数=len(diff),试验数=len(diff.columns),区块月数=size,最高年化相对财富=np.expm1(12*obsmax),候选半年全切相对财富年化=np.expm1(12*diff.BIN.mean()),模拟最好超过半年全切比例=(mx>=diff.BIN.mean()).mean(),模拟最好超过实际最好比例=(mx>=obsmax).mean()))
df=pd.DataFrame(rows);save(df,'多方案筛选偏差',False);print(df.round(4).to_string(index=False))
