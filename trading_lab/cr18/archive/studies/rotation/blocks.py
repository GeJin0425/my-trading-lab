"""用连续月份的收益差做敏感性分析，保留块内的时间依赖。"""
from rotation import *
rng = np.random.default_rng(81135)
results={k:run(*v) for k,v in models().items()}
e=pd.DataFrame({k:np.log(v.nav.loc[mi]).diff() for k,v in results.items()}).dropna()
n=len(e)
print(n,mi[0],mi[-1])
observations=[]
for b in (12,24,36):
    ids=(rng.integers(0,n,size=(20000,int(np.ceil(n/b))))[:,:,None]+np.arange(b)).reshape(20000,-1)[:,:n]%n
    for k,bench in [('Hold','50'),('Flat','50'),('Tilt','50'),('VolTilt','50'),('InvVol','50'),('VolTilt','InvVol'),('VolTilt','HL')]:
        diff=(e[k]-e[bench]).to_numpy()
        draws=diff[ids].mean(axis=1)*12
        q=np.quantile(draws,[.025,.975])
        observations.append(dict(months=b,strategy=k,reference=bench,relative_log_ann=diff.mean()*12,lower=q[0],upper=q[1]))
t=pd.DataFrame(observations)
print(t.round(5))
t.to_csv(root/'blocks.csv',index=False,float_format='%.7f')
