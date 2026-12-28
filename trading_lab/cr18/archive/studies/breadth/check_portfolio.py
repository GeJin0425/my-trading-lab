from pathlib import Path
import csv, math, statistics as s
from datetime import date
def read(name):
 with open(Path(__file__).resolve().parent / (name+'.csv')) as f: return list(csv.DictReader(f))
idx=read('series'); b=read('breadth')
D=[r['Date'] for r in idx]; A=[float(r['CYTR']) for r in idx]; H=[float(r['HLTR']) for r in idx]; R=[float(r['CY'])/float(r['HL']) for r in idx]
rA=[x/y-1 for x,y in zip(A[1:],A[:-1])]
rH=[x/y-1 for x,y in zip(H[1:],H[:-1])]
M=[i for i in range(len(D)-1) if D[i][:7]!=D[i+1][:7]]+[len(D)-1]
W={j['Date']:float(j['cy200'])-float(j['hl200']) for j in b}
def strategy(add=False,gross=False):
 res={}
 for im,i in enumerate(M):
  if i<120:continue
  a=s.stdev(rA[i-120:i]); h=s.stdev(rH[i-120:i])
  wa=h/(a+h)
  tilt=0.2 if R[i]<.35 else (-.2 if R[i]>.7 else 0)
  sb=[W.get(D[j]) for j in M[im-2:im+1]]
  diff=s.mean(sb) if None not in sb and len(sb)==3 else 0.
  offset=min(.15,max(-.15,diff/2)) if add else 0.
  target=min(1.,max(0.,wa+tilt+offset))
  vol=s.stdev(target*rA[j]+(1-target)*rH[j] for j in range(i-60,i))*math.sqrt(242.)
  k=min(1,.18/vol) if gross and D[i]>='2011-12-30' else 1.
  res[i+1]=(k*target,k*(1-target))
  if im>=len(M)-2:
   print('signal',D[i], 'ratio',round(R[i],5),'baseline',round(wa,6),'avg.diff',round(diff,6),'size',round(k,6),'vol',round(vol,6),'weights',[round(100*w,5) for w in [k*target,k*(1-target),1-k]])
 return res
def portfolio(signals):
 ca=.5/A[0]; ch=.5/H[0]; cash=0
 V=[]
 for i,d in enumerate(D):
  val=ca*A[i]+ch*H[i]+cash
  if i in signals:
   a,h=signals[i]
   costs=.001*(abs(a*val-ca*A[i])+abs(h*val-ch*H[i]))
   val-=costs
   ca=a*val/A[i];ch=h*val/H[i];cash=val*(1-a-h)
  V.append(val)
 return V
def stats(V,start,end='2026-12-25'):
 i=D.index(start); j=D.index(end)
 q=(date.fromisoformat(end)-date.fromisoformat(start)).days/365.25
 peak=i;dd=0; x=y=i
 for k in range(i+1,j+1):
  if V[k]>V[peak]:peak=k
  if (drop:=V[k]/V[peak]-1)<dd:dd=drop;x=peak;y=k
 print(start,end,'CAGR %.6f | MDD %.6f | peak %s trough %s | final %.6f'%(((V[j]/V[i])**(1/q)-1)*100,dd*100,D[x],D[y],V[j]/V[i]))
for ad,gs in [(False,False),(True,False),(True,True),(False,True)]:
 print('width',ad,'vol target',gs)
 nav=portfolio(strategy(ad,gs))
 for st in ('2011-12-30','2019-12-31'):
  stats(nav,st)
 stats(nav,'2011-12-30','2019-12-31')
