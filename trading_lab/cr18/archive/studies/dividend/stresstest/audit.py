"""按披露的16组次开成交日重算。仅核查交易执行和收益，不验证信号能否事先确定。"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
site = json.loads((BASE / 'site.json').read_bytes())
orders = pd.DataFrame(site['trades']).sort_values('seq')
days = pd.Index(site['series']['dates'], name='Date')
actual = pd.Series(site['series']['equity_strategy'], index=days)
p = pd.read_csv(BASE / 'prices/px.csv', index_col=0).loc[days]
b = pd.read_csv(BASE / 'bond/b.csv', index_col=0).loc[days]
assert len(days) == 1189 and days.is_unique and days.is_monotonic_increasing
assert len(orders) == 16 and not orders.open.any()
assert (p > 0).all().all() and (b > 0).all().all()
# 只读成交日期生成指令，独立核验这些日期确实紧跟披露的信号日。
switches = {}
for row in orders.itertuples():
    for label, asset in [('buy', 'E'), ('sell', 'B')]:
        day = getattr(row, label+'_date')
        assert days[days.get_loc(day)-1] == getattr(row, label+'_signal_date')
        assert day not in switches
        switches[day] = (asset, row.seq)
assert list(switches) == sorted(switches)

# 由红利ETF的收盘总回报反推出逐份分红，国债ETF六次派息与天天基金、 新浪u项一致。
# https://fundf10.eastmoney.com/fhsp_511260.html
# b.csv 已按除息日开盘复投，反解原始开盘和收盘以便独立计算三位前复权价。
de = (p.tr.div(p.tr.shift()) * p.raw.shift() - p.raw).fillna(0).round(6)
db = pd.Series({'2025-09-23':1.36, '2025-12-26':.833, '2026-03-25':.6711,
                '2026-06-25':1.2686, '2026-09-18':1.2747,'2026-12-22':2.0381}).reindex(days,fill_value=0.)
U = {'E':p[['open','raw']].rename(columns={'raw':'close'}), 'B':b.copy()}
D = {'E':de, 'B':db}
for day, amount in db[db > 0].items():
    op = U['B'].loc[day, 'open'] - amount
    U['B'].loc[day:] /= 1 + amount/op
np.testing.assert_allclose(U['B'], U['B'].round(3), atol=1e-8, rtol=0)
U['B'] = U['B'].round(3)
def qfq(asset):
    raw = U[asset]
    factors = (1 - D[asset]/raw.close.shift()).fillna(1)
    factor = factors.shift(-1, fill_value=1).iloc[::-1].cumprod().iloc[::-1]
    return raw.mul(factor, axis='index').round(3)
Q = {asset:qfq(asset) for asset in U}
T = {'E':p[['tr_open','tr']].rename(columns={'tr_open':'open','tr':'close'}), 'B':b}
assert not (de.loc[list(switches)] > 0).any()
assert not (db.loc[list(switches)] > 0).any()
assert (Q['E'].close.to_numpy() == np.array(site['series']['close'])).all()
for label in ['buy','sell']:
    np.testing.assert_allclose(U['E'].open.loc[orders[label+'_date']], orders[label+'_price_raw'])
    np.testing.assert_allclose(Q['E'].open.loc[orders[label+'_date']], orders[label+'_price'])

def replay(mode='raw', fee=.00005, delay_exit=False, skip10=False, init_bond=False, park=True):
    """raw 按原价整手、派息存现金至下次换仓。qfq 按前复权三位小数整手。tr 按全额再投资可有零股。"""
    price = {'raw':U, 'qfq':Q, 'tr':T}[mode]
    lot = 0 if mode == 'tr' else 100
    def fee_on(value):
        return max(.5, value*fee) if value > 0 and fee > 0 else 0
    cash = 100000.
    shares = 0.
    active = 'cash'
    if init_bond:
        assert mode == 'tr'
        shares = cash / price['B'].close.iloc[0]
        cash = 0.
        active = 'B'
    ledger = []
    for day in days:
        action = switches.get(day)
        charges = 0.
        dividend = 0.
        if mode == 'raw' and shares:
            dividend = shares * D[active][day]
            cash += dividend
        if action and not (skip10 and action[1] == 10):
            side, num = action
            col = 'close' if delay_exit and day == '2024-10-08' else 'open'
            if shares:
                proceeds = shares * price[active].at[day,col]
                charge = fee_on(proceeds)
                cash += proceeds - charge
                charges += charge
            if side == 'B' and not park:
                shares, active = 0.,'cash'
            else:
                op = price[side].at[day,col]
                qty = cash / ((1+fee)*op)
                shares = int(qty/lot)*lot if lot else qty
                charge = fee_on(shares*op)
                cash -= shares*op + charge
                charges += charge
                active = side
        assert cash > -1e-6
        nav = cash + (shares*price[active].at[day,'close'] if shares else 0.)
        ledger.append((nav,active,shares,cash,charges,dividend))
    return pd.DataFrame(ledger, columns=['nav','asset','units','cash','fees','dividend'], index=days)

def stats(nav):
    duration = (pd.Timestamp(days[-1])-pd.Timestamp(days[0])).days/365.25
    dd = nav/nav.cummax()-1
    return dict(final=nav.iloc[-1], cagr=(nav.iloc[-1]/nav.iloc[0])**(1/duration)-1,
                mdd=dd.min(),peak=nav.loc[:dd.idxmin()].idxmax(),trough=dd.idxmin())

def run():
    records = []
    for t in orders.itertuples():
        start, end = t.buy_date, t.sell_date
        g = T['E'].open[end]/T['E'].open[start]
        h = T['B'].open[end]/T['B'].open[start]
        row = dict(seq=t.seq,buy=start,sell=end,site_pnl=t.pnl_pct/100,equity=g-1,bond=h-1,excess=g-h)
        for tag, fee in [('005',.00005),('100',.001)]:
            # 股票买、卖两笔。若本来一直持债，则还需卖债和买回国债两笔。
            k = (1-fee)/(1+fee)
            row['equity_net_'+tag] = g*k-1
            row['roundtrip_net_'+tag] = g*k*k-1
            row['vs_hold_bond_'+tag] = g*k*k-h
        records.append(row)
    edges = pd.DataFrame(records)
    edges.to_csv(HERE/'roundtrips.csv', index=False, float_format='%.10f')
    print('Positive counts', (edges.select_dtypes('number')>0).sum())
    print(edges.loc[edges.excess < 0].to_string(index=False))
    replica = replay('qfq')
    assert replica.nav.round().eq(actual).all()
    replica['site'] = actual
    replica['diff'] = replica.nav.round()-actual
    replica.to_csv(HERE/'replica.csv', float_format='%.9f')
    series = {'reported':actual}
    for tag, fee in [('005',.00005),('100',.001)]:
        for m in ['qfq','raw','tr']:
            series[m+'_'+tag]=replay(m,fee).nav
        series['tr_start_bond_'+tag]=replay('tr',fee,init_bond=True).nav
        series['raw_cash_'+tag]=replay('raw',fee,park=False).nav
        series['raw_exit_at_close_oct8_'+tag]=replay('raw',fee,delay_exit=True).nav
        series['raw_skip10_'+tag]=replay('raw',fee,skip10=True).nav
    series['hold_bond']=b.close/b.close.iloc[0]*1e5
    series['hold_equity']=p.tr/p.tr.iloc[0]*1e5
    full = pd.DataFrame(series)
    full.to_csv(HERE/'paths.csv',float_format='%.8f')
    summary = pd.DataFrame({k:stats(v) for k,v in series.items()}).T.rename_axis('test')
    summary.to_csv(HERE/'summary.csv')
    print(summary.to_string())
    # 只统计从红利卖出日收盘至下一次买入前收盘的纯持债区间，避免把换仓日的红利隔夜误算成债券。
    windows=[]
    for i,t in enumerate(orders.itertuples()):
        start = t.sell_date
        end = orders.iloc[i+1].buy_signal_date if i+1 < len(orders) else days[-1]
        ref = b.close[end]/b.close[start]-1
        rec = {k:v[end]/v[start]-1 for k,v in series.items() if k in ['reported','qfq_005','raw_005','tr_005']}
        assert np.isclose(rec['tr_005'],ref)
        windows.append(dict(seq=t.seq,start=start,end=end,hold_bond=ref,**rec,
                            cash_ratio=replica.cash[start]/replica.nav[start],site_minus_bond=rec['reported']-ref))
    pd.DataFrame(windows).to_csv(HERE/'pure_bond.csv',index=False,float_format='%.10f')
    prior='2024-09-30'
    day='2024-10-08'
    print('Oct8 equity overnight',p.open[day]/p.raw[prior]-1,'bond intraday',b.close[day]/b.open[day]-1)
    print(full.loc[day]/full.loc[prior]-1)
    print('raw simple leg exit close 10',p.tr[day]/p.tr_open['2024-09-10']-1)
    print('bond pure period largest difference',max(abs(r['site_minus_bond']) for r in windows))
if __name__=='__main__':
    run()
