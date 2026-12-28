"""CR18 场内原始日线及除息现金，按交易日闭区间返回，使用 Python 标准库。

腾讯只取 day，网络失败时用新浪未复权日线。天天基金的每 10 份派息须与
新浪后复权常数的逐次增量相同。两源不一致或任一缺失，停止本轮发布。
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from http.client import HTTPException
import json
import re
import time
from urllib.request import Request, urlopen
import warnings

from cr18.funds import CODES


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _day(value):
    _require(date.fromisoformat(value).isoformat() == value, f"非法交易日 {value}")
    return value


def _positive(value):
    number = Decimal(str(value))
    _require(number.is_finite() and number > 0, f"无效价格、成交量或派息 {value}")
    return number


def _get(url):
    request = Request(
        url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn/"}
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=15) as response:
                return response.read().decode("utf-8-sig")
        except (OSError, HTTPException, UnicodeError) as error:
            if attempt == 2:
                raise OSError(f"ETF 数据读取失败 {url} {error}") from error
            time.sleep(1 + attempt)


def _tencent(code, first, end):
    symbol = "sh" + code
    rows, quote = [], None
    cursor = date.fromisoformat(first)
    while cursor.isoformat() <= end:
        # 留足余量，避免长区间受日线条数上限影响。
        stop = min(cursor + timedelta(days=499), date.fromisoformat(end))
        url = (
            "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?"
            f"param={symbol},day,{cursor},{stop},550,"
        )
        payload = json.loads(_get(url))
        _require(payload["code"] == 0, f"{code} 腾讯接口报错")
        data = payload["data"][symbol]
        _require(isinstance(data.get("day"), list), f"{code} 缺少未复权日线 day")
        rows.extend(data["day"])
        quote = data.get("qt", {}).get(symbol)
        cursor = stop + timedelta(days=1)
    return rows, quote


def _prices(code, first, end):
    try:
        rows, quote = _tencent(code, first, end)
    except OSError as error:
        warnings.warn(f"{error}，改用新浪原始日线并保留双源分红核验")
        text = _get(
            "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
            f"CN_MarketData.getKLineData?symbol=sh{code}&scale=240&ma=no&datalen=2000"
        )
        rows = [
            [r[k] for k in ("day", "open", "close", "high", "low", "volume")]
            for r in json.loads(text)
            if first <= r["day"] <= end
        ]
        quote = None
    bars = {}
    last = ""
    for row in rows:
        day = _day(row[0])
        _require(first <= day <= end and day > last, f"{code} 日线重复、越界或乱序 {day}")
        opening, closing, high, low, _ = map(_positive, row[1:6])
        _require(
            low <= min(opening, closing) <= max(opening, closing) <= high,
            f"{code} {day} 开收盘超出当日价格区间",
        )
        bars[day] = opening, closing
        last = day
    return bars, quote


def _sina_cash(code, text, start, end):
    """仅使用后复权常数的增量确定除息，无复权价格进入组合。"""
    prefix = re.match(rf"\s*var\s+sh{code}hfq\s*=\s*", text)
    _require(prefix, f"{code} 新浪除息响应标识不符")
    data, _ = json.JSONDecoder().raw_decode(text, prefix.end())
    rows = data["data"]
    _require(
        rows
        and int(data["total"]) == len(rows)
        and rows[-1]["d"] == "1900-01-01"
        and Decimal(rows[-1]["u"]) == 0,
        f"{code} 新浪除息历史缺失或截断",
    )
    cash = {}
    previous, last = Decimal(0), ""
    for row in reversed(rows):
        day = _day(row["d"])
        _require(
            last < day and Decimal(row["s"]) == 1 and Decimal(row["f"]) == 1,
            f"{code} {day} 除息顺序异常或存在非现金的份额调整",
        )
        current = Decimal(row["u"])
        if start <= day <= end:
            cash[day] = _positive(current - previous)
        last, previous = day, current
    return cash


def _fund_cash(code, html, days, start, end):
    """将登记日与场内交易日对齐，银华日利的基金除息日可能就是登记日。"""
    _require(f"({code})基金分红送配" in html, f"{code} 天天基金分红页面错误")
    tables = re.findall(r"<table\b[^>]*>(.*?)</table>", html, re.S | re.I)
    found = [t for t in tables if all(k in t for k in ("权益登记日", "除息日", "每10份分红"))]
    _require(len(found) == 1, f"{code} 天天基金分红表缺失或重复")
    rows = [
        re.sub(r"\s+|<[^>]*>", "", r)
        for r in re.findall(r"<tr\b[^>]*>(.*?)</tr>", found[0], re.S | re.I)
        if "<td" in r.lower()
    ]
    _require(rows, f"{code} 天天基金分红表为空")
    if rows in (["暂无分红信息!"], ["暂无分红信息！"]):
        return {}
    next_day = dict(zip(days, days[1:]))
    cash = {}
    iso = r"(\d{4}-\d{2}-\d{2})"
    pattern = rf"\d{{4}}年{iso}{iso}每10份派现金(\d+(?:\.\d+)?)元{iso}"
    for row in rows:
        match = re.fullmatch(pattern, row)
        _require(match, f"{code} 无法解析分红记录 {row[:80]}")
        record, ex, amount, pay = match.groups()
        _require(_day(record) <= _day(ex) <= _day(pay), f"{code} 分红日期异常 {row}")
        if record > end or pay < start:
            continue
        if code == "511880":
            if record == end:
                continue  # 截至登记日收盘尚未发生场内调整。
            _require(record in next_day, f"{code} 未找到登记日 {record} 的下一交易日")
            day = next_day[record]
        else:
            day = ex
        if start <= day <= end:
            _require(
                day in days and record in days and day <= pay and day not in cash,
                f"{code} {day} 分红交易日缺失或重复",
            )
            cash[day] = _positive(amount) / 10
    return cash


def _fetch_one(code, start, end):
    first = (date.fromisoformat(start) - timedelta(days=21)).isoformat()
    bars, quote = _prices(code, first, end)
    days = list(bars)
    _require(
        start in bars and end in bars and days[0] < start,
        f"{code} {start} 至 {end} 日线端点或前收盘缺失",
    )
    fund = _get(f"https://fundf10.eastmoney.com/fhsp_{code}.html")
    cash = _fund_cash(code, fund, days, start, end)
    factors = _get(f"https://finance.sina.com.cn/realstock/company/sh{code}/hfq.js")
    events = _sina_cash(code, factors, start, end)
    _require(cash == events, f"{code} 除息有差异，天天基金 {cash}，新浪 {events}")
    if quote:
        stamp = quote[30]
        _require(
            quote[2] == code and stamp[:8] >= end.replace("-", ""),
            f"{code} 实时报价与 {end} 日线不符",
        )
        if stamp[:8] == end.replace("-", ""):
            _require(
                stamp[8:12] >= "1500" and (_positive(quote[5]), _positive(quote[3])) == bars[end],
                f"{code} {end} 尚未收盘或报价与日线不符",
            )
            # 场内参考前收盘为上一收盘扣除当日每份派息，允许最小报价单位的取整。
            reference = bars[days[-2]][1] - cash.get(end, 0)
            _require(
                abs(reference - _positive(quote[4])) <= Decimal("0.0005"),
                f"{code} {end} 除息后前收盘不符，预期 {reference}，实报 {quote[4]}",
            )
    return {
        day: (float(op), float(cl), float(cash.get(day, 0)))
        for day, (op, cl) in bars.items()
        if day >= start
    }


def fetch_funds(start: str, end: str) -> dict[str, dict[str, tuple[float, float, float]]]:
    """首尾均为交易日。返回场内开盘、收盘及当日每份除息额，单位均为元。"""
    _require(_day(start) <= _day(end), "起始交易日晚于截止日")
    with ThreadPoolExecutor(max_workers=len(CODES)) as pool:
        prices = list(pool.map(lambda code: _fetch_one(code, start, end), CODES))
    _require(all(p.keys() == prices[0].keys() for p in prices), "四只 ETF 交易日不一致")
    return {day: {code: series[day] for code, series in zip(CODES, prices)} for day in prices[0]}
