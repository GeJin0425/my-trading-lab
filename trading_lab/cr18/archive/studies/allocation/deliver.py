from engine import *
def load(name):return pd.read_csv(name+'.csv',index_col=0,parse_dates=[0])
def readres(name):return pd.read_csv(name+'.csv',index_col=0)
def check():
    assert pd.to_datetime(obs.loc[regular,'execution']).tolist()==daily[daily.get_indexer(obs.index[regular])+1].tolist()
    for span in ['live','long']:
        a=read('nav_'+span)
        a.columns=['S5','L40','L60','L80','L100','D40','D60','D80','D100','LINE']
        np.testing.assert_allclose(a,load('nav_'+span)[a.columns],rtol=1e-7)
        for r in ['M','S6']:
            vv,_=simulate({'S5':A['S5']},span,flag=hist[r])
            np.testing.assert_allclose(vv.S5,read('check_'+span)[r],atol=1e-7)
        s=pd.read_csv('inputs/independent.csv')
        for t in s[s.span==span].itertuples():
            if t.dropped=='2018-19':continue
            model=t.model.replace('cap','L').replace('free','D')
            if t.dropped=='2024':m=readres('stress').query('span==@span & `case`=="no2024"').loc[model]
            else:
                m=readres('exclude_each_low_month')
                m=m[(m.window==span)&(m.exclude==t.dropped)].loc[model]
            assert abs(m.CAGR-t.ann)<1e-7 and abs(m.MDD-t.dd)<1e-7
    print('checked')
def chinese():
    a=readres('stress')
    p=readres('periods')
    w=pd.read_csv('low_weights.csv')
    s=pd.DataFrame({'代号':list(A),'名称':[m.name.iloc[0] for m in A.values()]}).set_index('代号')
    for span,k in [('live','2017起'),('long','2013起')]:
        group=a[(a.span==span)&(a['case']=='full')]
        s[k+'年化%']=group.CAGR*100
        s[k+'最大回撤%']=group.MDD*100
        s[k+'波动率%']=group.vol*100
        s[k+'低位平均目标%']=w[w.span==span].set_index('code').a*100
        s[k+'仅撤回2024年9月2日调仓改动后年化%']=a[(a.span==span)&(a['case']=='noAug24')].CAGR*100
        if span=='live':
            s['2024年低位均按原规则时年化%']=a[(a.span==span)&(a['case']=='no2024')].CAGR*100
            s['最新创业板%']=group.endCY*100
        v,data=simulate(A,span)
        t=v[['S5','L60','L80','L100','D100','LOWmild','LOWw','LINE','LINEw','ALL']].copy()
        roll=t/t.cummax()-1
        dataout={}
        for j in t.columns:
            u=data[:,:,list(A).index(j)]
            dataout[j+'净值']=v[j]
            dataout[j+'回撤']=roll[j]
            for l,n in enumerate(['创业板','初始中证红利','上证红利','国债','现金']):
                dataout[j+n]=u[:,l]
        dataout['当日比值']=q.CY/q.HL
        dataout['最近已执行月末比值']=pd.Series(R[regular].values,index=execs).reindex(v.index,method='ffill')
        for label,src in [('沪深300',read('CSI300').H00300),('中证红利',q.HLTR),('创业板',q.CYTR)]:
            dataout[label+'全收益']=src/src.loc[v.index[0]]
        save(pd.DataFrame(dataout,index=v.index),'每日组合'+k)
    sub=p[(p.span=='live')&(p.phase=='post22')]
    s['2022起年化%']=sub.CAGR*100;s['2022起最大回撤%']=sub.MDD*100
    s['2024年2月1日至10月8日内最大回撤%']=readres('episodes').query("window=='live' and start=='2024-02-01'").period_dd*100
    s.to_csv('30种配置比较.csv',encoding='utf-8-sig',float_format='%.2f')
    m=obs[regular].copy()[['execution','R','inverse','shift','vol60']]
    m.columns=['执行日','收盘比值','逆波动率配比','宽度调整','原配比预测年化波动']
    for k in A:m[k]=A[k].cy_weight
    save(m,'月末信号与创业板目标')

if __name__=='__main__':check();chinese()
