"""只用当月快照和已预计算好的200日均线复核科创50宽度。创业板由原V2月表中有效数量交叉核验。"""
from run import *
x=pd.read_csv('breadth_inputs.csv',parse_dates=['date'])
x=x[x['标的']=='科创50']
assert not x.duplicated(['date','code']).any()
x=x.dropna(subset=['close','ma200'])
g=x.assign(flag=x.close>x.ma200).groupby('date').flag
a=g.mean()
index=bw.loc['2021-05-31':].index
np.testing.assert_allclose(a.loc[index],bw.科创50.loc[index],atol=1e-9)
np.testing.assert_allclose((t.cyAbove/t.cyN).loc[index],bw.创业板指.loc[index],atol=1e-9)
assert (ix.loc['2020-07-23':obs[0]].shape[0]>=242)
print(len(index),'月宽度复核',g.size().loc[index].min(),g.size().loc[index].max())
