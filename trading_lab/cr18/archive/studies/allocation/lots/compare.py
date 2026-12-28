"""Load the local ETF, dividend, S5 and allocation snapshots. Run python compare.py."""
from boardlots import HERE,calendar,evaluate,tape
import pandas as pd
import numpy as np

def get_targets():
    raw=pd.read_csv(HERE/'weights.csv',dtype={'code':'str'},parse_dates=['execution'])
    assert raw.code.notna().all()
    schedule=calendar[tape.rebalance]
    for name,g in raw.groupby('code',sort=False):
        targets=g.sort_values('execution').set_index('execution')
        assert targets.index.equals(schedule),name
        allocation=tape[['cy','hl','reserve']].copy()
        w=targets[['cy_weight','hl_weight','cash']].to_numpy()
        assert np.isfinite(w).all() and w.min()>=-1e-10
        np.testing.assert_allclose(w.sum(axis=1),1,rtol=0,atol=1e-7)
        allocation.loc[schedule]=w.clip(min=0)
        assert allocation.iloc[0].equals(tape[['cy','hl','reserve']].iloc[0])
        yield name,allocation

def main():
    rows=[]
    targets=list(get_targets())
    for capital in [100000,1000000]:
        for rule,alloc in targets:
            rows.append(dict(rule=rule,**evaluate(tape.S5,alloc,capital,1)))
    report=pd.DataFrame(rows)
    benchmark=report[report.rule=='S5'].set_index('capital')
    for item in ['cagr','maxdd']:
        report[item+'_minus_S5_pp']=100*(report[item]-report.capital.map(benchmark[item]))
    report.to_csv(HERE/'summary.csv',index=False,float_format='%.10f')
    print(report[['rule','capital','terminal','cagr','maxdd','equity','cash','fees','orders','annual_turnover','unfilled_bond_days']].round(5).to_string(index=False))

if __name__=='__main__':main()
