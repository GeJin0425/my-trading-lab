from explore import *
g={**universe(),**second()}
sel=['M','S5','S6','S4','L','P','T','R','F','S7','S9','S15','U']
names={k:rules()[k][0] for k in sel}
alias={'S5':'t1R_0_0','S6':'t1R_2_0','S4':'sL_H_12','S7':'t12_2_0','S9':'sL3_4_0','S15':'s123_R3_0z'}
def load(f):return pd.read_csv(f+'.csv',index_col=0)
def daily(f):return pd.read_csv(f+'.csv',index_col=0,parse_dates=[0])
def deliver():
    a=load('screen_all')
    verified=load('independent')
    np.testing.assert_allclose(a.loc[verified.index,verified.columns],verified,atol=1e-9)
    seen={};codes={}
    for k,(name,args) in g.items():
        st=signal(**args)
        sig=st.tobytes()
        if sig not in seen:seen[sig]='P%03d'%(len(seen)+1)
        codes[k]=seen[sig]
    a.insert(0,'path',pd.Series(codes))
    a.insert(0,'stage',['初筛']*len(universe())+['补充探索']*len(second()))
    a.insert(0,'alias',[{v:k for k,v in alias.items()}.get(k,k if k in rules() else '') for k in a.index])
    save(a.join(pd.DataFrame({key:kw for key,(name,kw) in g.items()}).T,rsuffix='_arg'),'all_tests')
    rec=load('comparison')
    for k,k0 in alias.items():
        np.testing.assert_allclose(rec.loc[k,verified.columns].astype(float),a.loc[k0,verified.columns].astype(float))
    z=rec.loc[sel].copy()
    for c in list(z):
        if 'CAGR' in c or 'MDD' in c:z[c]=(z[c]*100).round(2)
        if 'pass' in c:z[c]=z[c].map({True:'是',False:'否'})
    z.index.name='代号'
    z.columns=['参数数','方案','2017起年化%','2017起最大回撤%','2013起年化%','2013起最大回撤%','前段年化%','前段最大回撤%','后段年化%','后段最大回撤%','2017起达标','2013起达标','前段达标','后段达标']
    z.to_csv('方案对比.csv',encoding='utf-8-sig',float_format='%.2f')
    for span in ['long','live']:
        a=daily('nav_'+span)[sel].join(ref[span][['HS300','CYTR','HLTR']])
        save(a/a.cummax()-1,'drawdowns_'+span)
        save(a,'curves_'+span)
        nv=a[['M','S5','S6','HS300','CYTR','HLTR']].copy()
        nv.columns=['原版净值','五参数净值','六参数净值','沪深300全收益','创业板全收益','中证红利全收益']
        for k,n in zip(['M','S5','S6'],['原版','五参数','六参数']):
            p=daily('positions_'+span+'_'+k)
            nv[n+'回撤']=a[k]/a[k].cummax()-1
            for var,name in zip(['CY','CSI','510880','511260','cash'],['创业板','初始中证红利','上证红利','国债','现金']):
                nv[n+name+'权重']=p[var]
        nv['510880偏离百分数']=pd.Series(I['x'],index=days)
        nv['RSI14']=pd.Series(I['r'],index=days)
        save(nv,'每日净值仓位'+('2013' if span=='long' else '2017'))
if __name__=='__main__':deliver()
