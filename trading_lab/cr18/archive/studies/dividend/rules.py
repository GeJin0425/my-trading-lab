"""按现行参数独立推导交易信号。公开成交记录仅用于核验，测试用信号由逐日价格、规模产生。"""
from blend import *
P=dict(dip=-2.5,low=1.,rsi_low=30.,floor=0.,ceil=5.,hard=16.,hot=4.,rsi_hot=75.,top=6.,back=2.5,gain=4.5,cross=67.5,wait=12,z=0.)
OLD=dict(dip=-1.67,rsi_low=31.67,ceil=4,hard=14,hot=5,rsi_hot=77.5,back=2.33,gain=3.5,wait=10)
def frame(code='510880',digits=3,window=250):
    if code=='510880':
        q=data("prices/qfq.csv")
        g=data("flow/sse.csv")
        q['scale']=g.scale
    else:q=data('transfer/'+code+'.csv')
    # 不依赖网页给出的z，按原始收盘与规模独立计算。
    u=np.log(q.scale/q.raw).diff(20)
    z=(u-u.rolling(252).mean())/u.rolling(252).std(ddof=0)
    c=q.qfq_close
    o=q.qfq_open
    if digits is not None:c=c.round(digits);o=o.round(digits)
    mean=c.rolling(window).mean()
    gap=100*(c/mean-1)
    up=c.diff().clip(lower=0).fillna(0).ewm(alpha=1/14,min_periods=14).mean()
    dw=(-c.diff()).clip(lower=0).fillna(0).ewm(alpha=1/14,min_periods=14).mean()
    rsi=100*up/(up+dw)
    return pd.DataFrame(dict(c=c,o=o,gap=gap,rsi=rsi,rising=mean>mean.shift(10),fast=c>c.rolling(10).mean(),z=z)).loc[d]
def signal(a,params=None,zlag=0,noflow=False,off=(),entry='open',slip=0.):
    p=P if params is None else {**P,**params}
    c,o,g,r,slope,above,flow=a.c.values,a.o.values,a.gap.values,a.rsi.values,a.rising.values,a.fast.values,a.z.shift(zlag).values
    flag=np.zeros(n,dtype=np.int8)
    log=[]
    last=-1000
    hold=False
    # 每日收盘决定下个可交易日，尾日即使有新信号也不执行。
    for i in range(1,n-1):
        if hold:
            peak=max(peak,g[i])
            exit_condition=(g[i]>=p['hard'] and 's1' not in off or
                  g[i]>=p['hot'] and r[i]>=p['rsi_hot'] and 's2' not in off or
                  peak>=p['top'] and g[i]<peak-p['back'] and 's3' not in off or
                  c[i]>=cost*(1+p['gain']/100) and r[i]<p['cross']<=r[i-1] and 's4' not in off)
            if exit_condition:
                last=i+1
                hold=False
                log.append((d[i],d[i+1],'SELL',g[i],r[i],flow[i]))
        elif i-last>=p['wait']:
            level=('b1' if g[i]<p['dip'] else 'b2' if g[i]<p['low'] and r[i]<p['rsi_low'] else
                    'b3' if p['floor']<=g[i]<=p['ceil'] and slope[i] and above[i] else '')
            if level and level not in off and (level=='b1' or noflow or flow[i]>=p['z']):
                cost=(o if entry=='open' else c)[i+1]*(1+slip)
                hold=True
                peak=g[i]
                log.append((d[i],d[i+1],level,g[i],r[i],flow[i]))
        flag[i+1]=hold
    return flag,pd.DataFrame(log,columns=['signal','execution','action','deviation','rsi','z'])
def standalone(flag):
    # 独立次收盘成交、初始现金、首次卖出后转债。
    w=np.zeros((n,5))
    w[:,2]=flag
    w[:,3]=np.maximum.accumulate(flag)-flag
    w[:,4]=1-w[:,2]-w[:,3]
    rt=(w[:-1]*rr['index'][1:]).sum(1)
    turn=np.abs(np.diff(w[:,:4],axis=0)).sum(1)
    res=pd.DataFrame(w,index=d,columns=['CY','CSIdiv','SHdiv','Bond','Cash'])
    res['turn']=np.r_[0,turn];res['clashes']=0.
    res['nav']=np.r_[1,np.cumprod(rt*(1-.001*turn))]
    return res
def many(flags,f=.25):
    # 向量化同一上层策略（A），子策略次收盘净额换仓，方便做信号扰动压力测试。
    flags=np.asarray(flags).T
    m=flags.shape[1]
    init,plan=plans['A']
    x=np.tile(init,(m,1))
    nav=np.ones((n,m))
    r=rr['index']
    for i in range(1,n):
        x*=r[i]
        if i in plan:
            a,h=plan[i]
            v=x.sum(axis=1)
            htr=max(0.,(h-a)/2) if f=="excess" else h*f
            target=np.column_stack([np.full(m,a),np.full(m,h-htr),htr*flags[i],htr*(1-flags[i]),np.full(m,1-a-h)])
            turnover=np.abs(v[:,None]*target[:,:4]-x[:,:4]).sum(axis=1)
            x=target*(v-.001*turnover)[:,None]
        else:
            switching=(flags[i]!=flags[i-1])
            amt=(x[:,2]+x[:,3])*(1-.001)/(1+.001)
            x[switching,2]=(amt*flags[i])[switching]
            x[switching,3]=(amt*(1-flags[i]))[switching]
        nav[i]=x.sum(axis=1)
    return nav
def batchstats(nav):
    ann=nav[-1]**(365.25/(d[-1]-d[0]).days)-1
    mdd=(nav/np.maximum.accumulate(nav,axis=0)-1).min(axis=0)
    return pd.DataFrame(dict(CAGR=ann,MaxDD=mdd))
def main():
    q=frame()
    real,trace=signal(q)
    print('最大偏差',np.max(np.abs(s.flow_z20.values-q.z.values)), np.max(np.abs(s.deviation.values-q.gap.values)), np.max(np.abs(s.rsi14.values-q.rsi.values)))
    assert np.isfinite(q.z).all()
    assert np.allclose(s.flow_z20.values,q.z.values,atol=.005001)
    assert np.array_equal(real,active)
    assert trace.signal.dt.strftime('%Y-%m-%d').tolist()==[j['date'] for j in site['signals']]
    trace.to_csv(OUT/'reconstructed.csv',index=False,float_format='%.8f')
    q.to_csv(OUT/'indicators.csv',float_format='%.9f')
    variants={'current':(q,{}),'old':(q,{'params':OLD}),'no_round':(frame(digits=None),{}),'own_close':(q,{'entry':'close'}),
      'no_flow':(q,{'noflow':True}),'lag1':(q,{'zlag':1}),'lag2':(q,{'zlag':2}),'lag5':(q,{'zlag':5}),
      'dip_only':(q,{'off':('b2','b3')}),'window220':(frame(window=220),{}),'window280':(frame(window=280),{}),
      'ref_slip20':(q,{'slip':.002})}
    for block in ['b1','b2','b3','s1','s2','s3','s4']:variants['no_'+block]=(q,{'off':(block,)})
    rows=[]
    tapes={}
    for tag,(inp,kw) in variants.items():
        z,log=signal(inp,**kw)
        tapes[tag]=z
        for label,p in [('solo',standalone(z)),('excess',path(f='excess',flag=z)),('A25',path(f=.25,flag=z)),('A50',path(f=.50,flag=z)),('A100',path(f=1,flag=z))]:
            rows.append(dict(variant=tag,sleeve=label,sells=(log.action=='SELL').sum(),changed=(z!=real).sum(),**report(p)))
    rect=pd.DataFrame(rows)
    rect.to_csv(OUT/'variants.csv',index=False,float_format='%.9f')
    pd.DataFrame(tapes,index=d).to_csv(OUT/'flags.csv')
    print(rect[rect.sleeve=='A25'][['variant','sells','changed','CAGR','MaxDD']].round(5).to_string(index=False))
    rng=np.random.default_rng(1337)
    # 随机扰动，所有样本都统计，不按收益筛选参数。以百分点为单位。
    radii=dict(dip=.5,low=.5,rsi_low=3.,floor=.5,ceil=1.,hard=2.,hot=1.,rsi_hot=3.,top=1.,back=.5,gain=1.,cross=2.5,wait=3,z=.25)
    pars=[{k:float(P[k]+rng.uniform(-v,v)) if k!='wait' else int(rng.integers(9,16)) for k,v in radii.items()} for j in range(1000)]
    sim=[signal(q,params=p)[0] for p in pars]
    # 每次把整串0/1平移若干交易日并循环接回。保留每一段持续长度。只作描述性安慰剂对照。
    placebo=[np.roll(real,i) for i in range(n)]
    for f in [.25,.50,1.,"excess"]:
        tag=f if f=="excess" else int(f*100)
        np.testing.assert_allclose(many([real],f)[:,0],path(f=f).nav,atol=1e-10)
        jitter=batchstats(many(sim,f))
        zero=batchstats(many(placebo,f))
        print('f',f,'jitter',jitter.quantile([.05,.5,.95]).round(4).to_dict(),'placebo', zero.iloc[1:].quantile([.05,.5,.95]).round(4).to_dict())
        pd.concat([jitter,pd.DataFrame(pars)],axis=1).to_csv(OUT/f'jitter_{tag}.csv',index=False,float_format='%.7f')
        zero.to_csv(OUT/f'placebo_{tag}.csv',index_label='shift',float_format='%.9f')
if __name__=='__main__':main()
