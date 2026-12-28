from engine import *
def apply_alt(w,free=False,voltarget=.18):
    out=A['S5'].copy()
    w=cap(w)
    vol,size=exposure(w,voltarget)
    size=np.where(free,1.,size)
    out['w']=w;out['vol']=vol;out['size']=size
    out['cy_weight']=size*w;out['hl_weight']=size*(1-w);out['cash']=1-size
    return out
def revert(models,mask):
    return {k:t.where(~mask,A['S5']) for k,t in models.items()}
def getstats(m,span,scenario,**kwargs):
    v,weights=simulate(m,span,**kwargs)
    a=stats(v,weights)
    a['span']=span;a['case']=scenario
    a['delta_CAGR']=a.CAGR-a.loc['S5','CAGR']
    a['delta_MDD']=a.MDD-a.loc['S5','MDD']
    return a
def batches():
    low=R<.35
    d=dates
    outs=[];turns=[];annual=[];wa=[];wo=[]
    for sp in ['live','long']:
        valid=(execs>pd.Timestamp(starts[sp]))
        eligible=valid.reindex(d,fill_value=False)
        l=eligible&low
        tags=(l&~l.shift(1,fill_value=False)).cumsum()
        print(sp,l.sum(),tags.max())
        dates0=d[l]
        v,w=simulate(A,sp)
        examples=[]
        for i,k in enumerate(A):
            df=A[k].loc[l]
            row=dict(code=k,span=sp,low_n=len(df),a=df.cy_weight.mean(),amin=df.cy_weight.min(),amax=df.cy_weight.max(),h=df.hl_weight.mean(),cash=df.cash.mean(),clipped=(df['size']<1).sum(),exante_vol=df.vol.mean())
            examples.append(row)
        wa+=examples
        for kind,rest in [('full',A),('noAug24',revert(A,d.to_series()==pd.Timestamp('2024-08-30'))),('no2024',revert(A,low&(d.year==2024))),('onlyLow',revert(A,~low)),('onlyHigh',revert(A,R<=.70))]:
            outs.append(getstats(rest,sp,kind))
        for kind,kw in [('tripleFee',dict(fee=.003)),('lagMonth1',dict(lag=1)),('lagMonth5',dict(lag=5)),('lagBoth1',dict(lag=1,delay_order=1)),('M',dict(flag=hist.M)),('S6',dict(flag=hist.S6)),('earlierS5',dict(flag=old))]:
            outs.append(getstats(A,sp,kind,**kw))
        for i in range(1,tags.max()+1):
            mask=(tags==i)&l
            a=d[mask][0];z=d[mask][-1]
            begin=execs[a];end=execs.iloc[execs.index.get_loc(z)+1]
            v2,_=simulate(revert(A,mask),sp)
            res=stats(v2)
            res['start']=begin;res['end']=end;res['n']=mask.sum();res['window']=sp
            res['rel_if_included']=v.iloc[-1]/v2.iloc[-1]-1
            res['CAGR_diff_vs_S5_without_episode']=res.CAGR-stats(v).loc['S5','CAGR']
            res['period_return']=v.loc[end]/v.loc[begin]-1
            sub=v.loc[begin:end]
            res['period_dd']=(sub/sub.cummax()-1).min()
            turns.append(res)
        for m in dates0:
            vs,_=simulate(revert(A,d.to_series()==m),sp)
            a=stats(vs)
            a['window']=sp;a['exclude']=m
            a['delta_ann_vs_S5']=a.CAGR-a.loc['S5','CAGR']
            a['increment']=np.log(v.iloc[-1]/vs.iloc[-1])
            a['share']=a.increment/np.log(v.iloc[-1]/v.S5.iloc[-1]).replace(0,np.nan)
            wo.append(a)
        for phase,x in [('pre22',v.loc[:'2022-01-28']),('post22',v.loc['2022-01-28':]),('to2023',v.loc[:'2023-12-31']),('to_sep23_24',v.loc[:'2024-09-23']),('since2025',v.loc['2024-12-31':]),('rally6',v.loc['2024-09-23':'2024-10-08'])]:
            rep=stats(x) if phase!='rally6' else pd.DataFrame({'final':x.iloc[-1]/x.iloc[0]})
            rep['phase']=phase;rep['span']=sp;annual.append(rep)
        for opt in ['noAug24','no2024']:
            mask=(d.to_series()==pd.Timestamp('2024-08-30')) if opt=='noAug24' else low&(d.year==2024)
            t,_=simulate(revert(A,mask),sp)
            save(t,'nav_'+sp+'_'+opt)
    for seq,fn in [(outs,'stress'),(turns,'episodes'),(annual,'periods'),(wo,'exclude_each_low_month')]:
        save(pd.concat(seq).rename_axis('code'),fn)
    save(pd.DataFrame(wa),'low_weights',False)
def variants():
    # 改变低位门槛，保持标准版原始门槛以外不变。另做同一门槛下的成对对照
    zz={}
    for p in np.arange(30,41):
        mask=R<p/100
        st=usual(lo=p/100)
        zz[str(p)+'_S5']=apply_alt(st)
        for pct in (60,80,100):
            zz[str(p)+'_L'+str(pct)]=apply_alt(st.mask(mask,pct/100))
            zz[str(p)+'_D'+str(pct)]=apply_alt(st.mask(mask,pct/100),mask)
        zz[str(p)+'_LOWw']=apply_alt(usual(lo=p/100,width=breadth.mask(mask,breadth.clip(lower=0))))
        zz[str(p)+'_ALL']=apply_alt(st.mask(mask,1).mask(R>.7,0))
    out=[]
    for sp in ['live','long']:
        for test,rules in [('all',zz),('noAug24',{k:f.where(dates.to_series()!=pd.Timestamp('2024-08-30'),zz[k[:2]+'_S5']) for k,f in zz.items()})]:
            v,_=simulate(rules,sp)
            table=stats(v)
            table['span']=sp;table['test']=test
            table['threshold']=[int(k[:2])/100 for k in table.index]
            table['version']=[k[3:] for k in table.index]
            table['diff_vs_matching']=table.CAGR-[table.loc[k[:2]+'_S5','CAGR'] for k in table.index]
            out.append(table)
    save(pd.concat(out),'threshold')
    smooth=[]
    for sp in ['live','long']:
        for goal in [.15,.18,.21]:
            forms={k:apply_alt(A[k].w,voltarget=goal) for k in ['S5','L60','L80','L100','ALL','LOWw','LINE','LINEw']}
            smooth.append(getstats(forms,sp,'cap'+str(goal)))
    save(pd.concat(smooth),'vol_target')
if __name__=='__main__':batches();variants()
