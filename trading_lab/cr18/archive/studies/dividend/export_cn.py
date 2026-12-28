from blend import *
N=data('result/nav.csv')
W=data('result/daily_A_50.csv')
T=data('inputs/targets.csv')
Q=data('result/indicators.csv')
X=data('result/reconstructed.csv')
A=T.dropna(subset=['execution'])
exdays=pd.DatetimeIndex(A.execution)
j=A.reindex(d)
ordered=d.isin(exdays)
switch=W.signal.diff().fillna(0)
ops=np.select([(switch>0)&ordered,(switch<0)&ordered,(switch>0),(switch<0),ordered],['月调仓及转上证红利','月调仓及转国债','转上证红利','转国债','月调仓'],'')
ops[0]='原组合期初持仓'
csv=pd.DataFrame({'收盘动作':ops,'组合净值_切换50%':W.nav,'原组合净值':N.A_0,'组合净值_切换25%':N.A_25,'组合净值_切换75%':N.A_75,'组合净值_切换100%':N.A_100,'仅切换超过原股票一半的红利预算':N.A_excess,'沪深300全收益净值':N.HS300,'创业板指全收益净值':N.CY,'中证红利全收益净值':N.HL,'50%版回撤(%)':100*(W.nav/W.nav.cummax()-1),
'50%版创业板(%)':W.CY*100,'50%版中证红利(%)':W.CSIdiv*100,'50%版上证红利510880(%)':W.SHdiv*100,'50%版国债511260(%)':W.Bond*100,'50%版现金(%)':W.Cash*100,'创业板指除以中证红利':ratio.loc[d], '510880收盘价':px.raw,'510880相对250日线偏离(%)':Q.gap,'RSI14':Q.rsi,'20日份额变化标准分':Q.z,'当日收盘信号_次日执行':X.action.reindex(d).map({'b1':'进入红利 B1','b2':'进入红利 B2','b3':'进入红利 B3','SELL':'转入国债'}),'月末创业板宽度或截止日观察(%)':j.cy200*100,'月末中证红利宽度或截止日观察(%)':j.hl200*100},index=d)
csv.to_csv('daily-cn.csv',index_label='交易日',float_format='%.6f',encoding='utf-8-sig')
assert (W.iloc[:,:5].sum(axis=1)-1).abs().max()<1e-8
assert sum(switch!=0)==32 and sum(ordered)==59
assert len(csv)==1189
