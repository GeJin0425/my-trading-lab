from run import *
p=(ix[ids[0]]/ix[ids[1]]).loc['2020-07-23':]
def switch(x):
    return .5-.5*np.sign(x-.5)
def stress():
    sig=signals[['V2','CY50','SC50','EQ','HALF','BIN','REV']].copy()
    intervals=list(dict.fromkeys([80,100,110,120,121,122,132,142,160,181,200,220,242]))
    for n in intervals:
        pct=(p.rolling(n).rank()-1)/(n-1)
        sig[str(n)+'日']=switch(pct)
    p0=(p.rolling(121).rank()-1)/120
    for offset in [1,2,3,5]:
        sig['提前'+str(offset)+'日观察']=switch(p0.shift(offset))
    for threshold in [.40,.45,.55,.60]:
        sig['阈值'+str(int(round(threshold*100)))]=.5-.5*np.sign(p0-threshold)
    sig['留25%']=.25+.50*sig.BIN
    sig['留10%']=.10+.80*sig.BIN
    sig['半年全切追强']=1-sig.BIN
    sig['价格指数']=switch(((ix['399006']/ix['000688']).loc['2020-07-23':].rolling(121).rank()-1)/120)
    assert not sig.isna().any().any()
    nav=simulate(sig)[0];stats0=stats(nav)
    stats0['每年成长内部比例变更次数']=(sig.diff().abs()>1e-9).sum()/((nav.index[-1]-nav.index[0]).days/365.25)
    stats0['截至2025年底年化']=stats(nav.loc[:'2025-12-31']).年化收益
    stats0['与121日决策不同次数']=sig.ne(sig.BIN,axis=0).sum()
    etfs=stats(simulate(sig,use_etf=True)[0])
    stats0['ETF年化']=etfs.年化收益;stats0['ETF回撤']=etfs.最大回撤
    save(stats0,'全切换敏感性')
    save(sig,'全切换月末选择')
    print(stats0[['年化收益','最大回撤','截至2025年底年化','与121日决策不同次数','ETF年化']].round(4).to_string())
    print('monthly decisions',sig.BIN.value_counts().to_dict(),'switch count',(sig.BIN.diff().abs()>.5).sum())
    print('switch dates')
    print(z[['执行日','成长目标','分位121']].assign(w=sig.BIN).loc[(sig.BIN.diff().abs()>.5)|(sig.index>='2025-12')].round(4).to_string())
    annual=nav[['V2','CY50','SC50','EQ','HALF','BIN','REV']].pct_change().iloc[1:]
    sr=annual.loc['2024-09-24':'2024-10-08'];print('rally',((1+sr).prod()-1).round(5))
    rows=[]
    for n in [484,726]:
        s=signals[['V2','CY50','SC50','EQ','HALF','BIN','REV']].copy()
        for j in [242,n]:
            s[str(j)+'日']=switch((p.rolling(j).rank()-1)/(j-1))
        s=s.dropna()
        dt=z.执行日.loc[s.index[0]].strftime('%Y-%m-%d')
        q=stats(simulate(s,first=dt)[0])
        print(dt,q[['年化收益','最大回撤']].round(4));rows.append(q)
    save(pd.concat(rows),'全切换长窗口')
if __name__=='__main__':stress()
