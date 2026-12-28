"""历史反查、异基金迁移与分段结果。先运行 early/early.py、blend.py 和 rules.py。"""
from rules import *
def metrics(s):
    ann=(s.iloc[-1]/s.iloc[0])**(365.25/(s.index[-1]-s.index[0]).days)-1
    return pd.DataFrame(dict(CAGR=ann,MaxDD=(s/s.cummax()-1).min(),total=s.iloc[-1]/s.iloc[0]-1))
def show_stages(paths,times):
    return pd.concat({stage:metrics(paths.loc[a:b]) for stage,a,b in times},names=['period','name'])
def prehistory():
    ix=raw.loc['2011-12-30':].index
    full=data('prices/px.csv').tr
    er=data('early/daily.csv')
    k=alltargets.query("rule=='A'").set_index('execution').dropna(subset=['stock'])
    rebal={ix.get_loc(m): (r.cy_weight,r.hl_weight) for m,r in k.iterrows() if m in ix}
    port=vol.run(alltargets.query("rule=='A'"))
    nav0=port.nav.loc[ix]/port.nav.loc[ix[0]]
    init=port.loc[ix[0]]
    fact=factors(np.column_stack((raw.CYTR.loc[ix],raw.HLTR.loc[ix],full.loc[ix],np.ones(len(ix)),np.ones(len(ix)))))
    def price_only(sh,flag):
        # 股票、现金子仓拆开记账。所有交易均在次收盘，信号沿用次开虚拟成本。
        x=np.array([init.cy,init.hl,0.,0.,1-init.cy-init.hl])
        v=[1.]
        for i in range(1,len(ix)):
            x*=fact[i]
            if i in rebal:
                a,h=rebal[i]
                tac=max(0.,(h-a)/2) if sh=="excess" else h*sh
                new=np.array([a,h-tac,tac*flag[i],tac*(1-flag[i]),1-a-h])
                x=new*(x.sum()-.001*np.abs(x[:3]-new[:3]*x.sum()).sum())
            elif flag[i]!=flag[i-1]:
                pr=x[2]+x[3]
                if flag[i]:x[2],x[3]=pr/1.001,0.
                else:x[2],x[3]=0.,pr*.999
            v.append(x.sum())
        return np.array(v)
    paths={'base':nav0.to_numpy()}
    for rule in ['no_flow','only_B1']:
        for variant in ['rounded3','primary']:
            p=er[(er.rule==rule)&(er.window=='continuous')&(er.variant==variant)]
            assert p.index.equals(ix)
            for f in (0,.25,.5,1.,"excess"):
                v=price_only(f,p.held.to_numpy())
                if f==0:np.testing.assert_allclose(v,nav0,atol=2e-9)
                else:paths[f"{rule}_{variant}_{'excess' if f=='excess' else int(f*100)}"]=v
    nv=pd.DataFrame(paths,index=ix)
    hist=show_stages(nv,[('early',ix[0],d[0]),('late',d[0],ix[-1]),('full',ix[0],ix[-1]),('early1',ix[0],'2016-12-30'),('early2','2016-12-30',d[0])])
    hist.to_csv(OUT/'long_proxy.csv',float_format='%.9f')
    nv.to_csv(OUT/'long_proxy_nav.csv',float_format='%.9f')
    print(hist.loc['early'].round(4))
def transfer():
    out=[]
    sig={}
    for code,mo in [('515180','market'),('515080','market80')]:
        # 同一条中证红利ETF同时承担底仓和择时仓，交易成本以该产品当日合计买卖来计算。
        rr['same_assets']=rr[mo].copy()
        rr['same_assets'][:,2]=rr[mo][:,1]
        for digits in [3,None]:
            z=frame(code,digits=digits)
            assert np.isfinite(z.z).all()
            sig[(code,digits)]=signal(z)[0]
        for source,fg in [('fixed',active),('510880',active),(code,sig[(code,3)]),(code+'_full',sig[(code,None)])]:
            for f in ([0] if source=='fixed' else [.25,.5,1.]):
                p=path(kind='same',flag=fg,f=f)
                out.append(dict(hold=code,signal=source,part=f,completed=np.sum(np.diff(fg)==-1) if f else 0,**report(p)))
        for f in [.25,.5,1.]:
            p=path(mode=mo,flag=active,f=f)
            out.append(dict(hold=code+'+510880',signal='510880',part=f,completed=16,**report(p)))
    rr['same_assets']=rr['index'].copy()
    rr['same_assets'][:,2]=rr['index'][:,1]
    out=pd.DataFrame(out)
    out.to_csv(OUT/'transfer.csv',index=False,float_format='%.9f')
    print(out[['hold','signal','part','completed','CAGR','MaxDD']].round(4).to_string(index=False))
def recent():
    work=data(OUT/'nav.csv')[['A_0','A_excess','A_25','A_50','A_75','A_100','A_25_fixed','A_50_fixed','A_25_same','A_50_same','HS300','CY','HL']]
    times=[('2022..24',d[0],'2024-12-31'),('2025..freeze','2024-12-31','2026-09-07'),('2025..end','2024-12-31',d[-1]),('post_selection','2026-09-08',d[-1]),('post_site','2026-09-21',d[-1])]
    seg=show_stages(work,times)
    seg.loc[seg.index.get_level_values(0).str.startswith('post_'),'CAGR']=np.nan
    seg.to_csv(OUT/'tuning_stages.csv',float_format='%.9f')
    print(seg.query("name in ['A_0','A_excess','A_25','A_50','A_100']").round(4))
    # 滚动252日回报，窗口高度重叠。
    roll=work.pct_change(252).dropna()
    adv=roll.sub(roll.A_0,axis=0)
    pd.DataFrame(dict(n=adv.shape[0],beat=(adv>0).mean(),median_excess=adv.median(),min_excess=adv.min(),worst_end=adv.idxmin())).to_csv(OUT/'rolling252.csv')
    print('rolling', (adv>0).mean().round(3).to_dict())
if __name__=='__main__':prehistory();transfer();recent()
