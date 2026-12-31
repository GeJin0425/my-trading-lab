"""同一个指数的几只 ETF 里换便宜的：算溢价，手里那只贵太多就换。"""

from bisect import bisect_left, bisect_right

GAP = 0.03           # 比同类最便宜的贵 3 个百分点以上才换
MIN_AMOUNT = 5e7     # 20 日平均成交额不到 5000 万元的不换进去
NASDAQ = ("sh513100", "sz159941", "sh513300", "sz159632", "sz159501", "sz159513", "sz159659", "sz159660", "sz159696",
          "sh513110", "sh513390", "sh513870")
SP500 = ("sh513500", "sh513650", "sz159612", "sz159655")


def unsplit(series):
    """把份额拆分还原。单日变动超过四成只可能是拆分。"""
    out, factor, last = {}, 1.0, None
    for day in sorted(series):
        v = series[day]
        if last and not 0.6 < v / last < 1.7:
            factor *= v / last
        out[day], last = v / factor, v
    return out


def premium(raw, nav, index, days):
    """每天收盘价比净值贵多少。

    海外基金的净值晚一天才公布，所以用两个交易日前的净值，按指数和汇率推到前一晚的美股收盘。
    index 是指数折成人民币，每个美股交易日一个数。
    """
    raw, nav = unsplit(raw), unsplit(nav)
    known, us, out = sorted(nav), sorted(index), {}
    for i, day in enumerate(days):
        if day not in raw or i < 2:
            continue
        j = bisect_right(known, days[i - 2]) - 1
        k = bisect_left(us, day) - 1
        m = bisect_right(us, known[j]) - 1 if j >= 0 else -1
        if min(j, k, m) >= 0:
            out[day] = raw[day] / (nav[known[j]] * index[us[k]] / index[us[m]]) - 1
    return out


def path(start, funds, days, fee, lead=()):
    """从 days[0] 拿着 start 开始，当天收盘看，下一个交易日收盘换。

    funds 是 {代码: (复权价, 溢价, 成交额)}。lead 是之前的交易日，只用来看成交额。返回每天的净值、代码、溢价，换过的记录，
    和最后一天收盘定下、还没换的 (代码, 便宜多少)，没有就是 None。
    """
    held, nav, pending = start, 1.0, None
    out, switches = {days[0]: (1.0, held, funds[held][1].get(days[0]))}, []
    calendar = [*lead, *days]
    for i, day in enumerate(days[1:], 1):
        price = funds[held][0]
        nav *= price[day] / price[days[i - 1]]
        if pending:
            nav *= (1 - fee) ** 2
            switches.append((day, held, pending[0], pending[1]))
            held, pending = pending[0], None
        mine = funds[held][1].get(day)
        rivals = [(p[day], code) for code, (_, p, amount) in funds.items() if day in p and liquid(amount, calendar, i + len(lead))]
        if mine is not None and rivals:
            best, code = min(rivals)
            if mine - best > GAP:
                pending = code, mine - best
        out[day] = nav, held, mine
    return out, switches, pending


def liquid(amount, days, i):
    recent = days[max(0, i - 19):i + 1]
    return len(recent) == 20 and all(d in amount for d in recent) and sum(amount[d] for d in recent) / 20 >= MIN_AMOUNT
