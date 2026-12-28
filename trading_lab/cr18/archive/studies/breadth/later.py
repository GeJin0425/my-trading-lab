from models import *
def test():
    checks();sig=signals()
    ports=alloc(sig)
    early=stats(ports,start,cut)
    pick=winner(early)
    assert pick==(root/'early-pick.txt').read_text().strip()
    riskpick=early.calmar.idxmax()
    choice=[baseID,pick,riskpick,'base_vol','trend_full','reverse_full','change_full','confirm_full','base_hot','base_weak','base_fall','base_tail']
    print('Training best with no tradeoff:',pick,'maximum Calmar:',riskpick)
    sets=[]
    for stage,a,b in [('early',start,cut),('late',cut,end),('all',start,end),('through2025',start,'2025-12-31'),('2020-23',cut,'2023-12-29'),('2024-26','2023-12-29',end),('2020-25',cut,'2025-12-31'),('2016-19','2015-12-31',cut)]:
        s=stats(ports,a,b)
        if stage in ['all','late']:
            print(stage,s.loc[choice,['ann','mdd','vol','calmar','turn','equity','both']].round(5).to_string())
            print('both:',s[s.both].index.tolist())
        sets.append(s.assign(Stage=stage))
    full=pd.concat(sets).reset_index()
    full.insert(1,'Chinese',[title(z) for z in full.rule])
    full.to_csv(root/'results.csv',index=False,float_format='%.8f')
    for n in [5,7]:
        s,t=walk(sig,ports,yrs=n)
        p=run(s)
        t['return']=[p.nav.loc[:str(y)].iloc[-1]/p.nav.loc[previous(y)]-1 for y in t.year]
        t.to_csv(root/f'walk{n}.csv',index=False,float_format='%.7f')
        print('walk',n,score(p,cut,end),t.to_string(index=False))
        ports['walk'+str(n)]=p
    chosen=list(dict.fromkeys(choice+['walk5','walk7']))
    d=pd.DataFrame({k:ports[k].nav for k in chosen}).loc[start:]
    d=(d/d.iloc[0]);d.to_csv(root/'daily_nav.csv',float_format='%.8f')
    a=d.resample('YE').last().pct_change().iloc[1:]
    a.index=a.index.year
    a.to_csv(root/'yearly.csv',float_format='%.7f')
    print(a[[baseID,pick,riskpick,'base_vol']].round(3).to_string())
    print(full[(full.rule.isin([pick,riskpick,baseID,'base_vol']))&(~full.Stage.isin(['early','all','late']))][['rule','Stage','ann','mdd']].round(5).to_string(index=False))
if __name__=='__main__':test()
