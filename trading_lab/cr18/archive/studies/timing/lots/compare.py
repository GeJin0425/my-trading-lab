"""Run python compare.py using the supplied snapshots."""
from boardlots import HERE,read,calendar,evaluate,tape
import pandas as pd
def main():
    states=read('signals.csv')
    assert states.index.equals(calendar)
    runs=[]
    for capital in [100000,1000000]:
        for label,signal in states.items():
            runs.append(dict(rule=label,**evaluate(signal,tape,capital,1)))
    a=pd.DataFrame(runs)
    b=a[a.rule=='M'].set_index('capital')
    for metric in ['cagr','maxdd']:
        a[metric+'_minus_M_pp']=100*(a[metric]-a.capital.map(b[metric]))
    a.to_csv(HERE/'summary.csv',index=False,float_format='%.10f')
    print(a[['rule','capital','terminal','cagr','maxdd','equity','cash','orders','unfilled_bond_days','cagr_minus_M_pp','maxdd_minus_M_pp']].round(6).to_string(index=False))
if __name__=='__main__':main()
