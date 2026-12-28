from test import *
c=idx.loc[tgt.loc['2023-09-28':].index,['399006','399673','000688','931643','000698']]
alt=c.div(c['399006'],axis=0).mul(tgt.R.reindex(c.index),axis=0);save(alt,'勿套阈值示例')
wt=pd.read_csv('summary.csv',index_col=0)
con=pd.DataFrame({'成分数量':wt.gt(0).sum(),'前十合计%':wt.apply(lambda x:x.nlargest(10).sum()),'第一权重%':wt.max(),'创业板占比%':wt.loc[wt.index<600000].sum(),'权重等效持股数':1/((wt/wt.sum())**2).sum()})
save(con,'权重集中度');print(con.round(2))
v=read('五指数2023净值')[names]
ranges=[('起点至低比值信号前','2023-09-28','2024-02-01'),('低比值加仓至反弹前','2024-02-01','2024-09-23'),('加仓后反弹六日','2024-09-23','2024-10-08'),('调低成长仓至期末','2024-10-08','2026-12-25')]
out=[]
for desc,a,b in ranges:
    s=p.loc[b]/p.loc[a]-1;t=v.loc[b]/v.loc[a]-1
    print(desc,a,b,'avg weight',ref.loc[a:b].创业板.iloc[:-1].mean())
    print(pd.DataFrame([s,t],index=['单独','组合']).round(4))
    out.append(pd.DataFrame({'区间':desc,'起点':a,'末日':b,'单持期间收益':s,'组合期间收益':t,'期间原版平均期初成长仓':ref.loc[a:b].创业板.iloc[:-1].mean()}))
save(pd.concat(out),'行情分解')
