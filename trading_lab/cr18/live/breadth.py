"""CR18 point-in-time breadth using E Fund PCFs and Sina adjusted daily closes.

Run from the CR18 root with python3 -m live.breadth YYYY-MM-DD. No API key,
persistent stock cache or dashboard output. Missing market data aborts the run.
"""

from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, time, timezone, timedelta
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen, Request
import csv
import json
import math
import re
import time as clock

DATA = Path(__file__).resolve().parents[1] / "data" / "signals"
FUNDS = ("159915", "515180")
MARKETS = {"101": "sh", "102": "sz", "106": "bj"}
ALIASES = {"300114": "302132", "834599": "920599"}
PCF = "https://api.efunds.com.cn/xcowch/front/etffund/stocklist"
BARS = (
    "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
)
FACTORS = "https://finance.sina.com.cn/realstock/company/{}/hfq.js"
CHINA = timezone(timedelta(hours=8))
LIMIT = 550


class BreadthError(ValueError):
    """A date, basket, or quote failed validation. Do not substitute a prior day."""


def require(ok, reason):
    if not ok:
        raise BreadthError(reason)


def _fetch(url):
    req = Request(
        url,
        headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json, text/javascript, */*"},
    )
    for attempt in range(3):
        try:
            with urlopen(req, timeout=12) as response:
                return response.read().decode("utf-8")
        except (OSError, HTTPException, UnicodeError) as exc:
            if attempt == 2:
                raise BreadthError(f"行情源读取失败 {url} · {exc}") from exc
            clock.sleep(1 + attempt)


def _pcf(fund, day):
    params = urlencode(dict(fundCode=fund, tDate=day, listType=1))
    try:
        payload = json.loads(_fetch(PCF + "?" + params))
    except json.JSONDecodeError as exc:
        raise BreadthError(f"{fund} {day} 申赎清单格式错误") from exc
    require(isinstance(payload, dict), f"{fund} {day} 申赎清单响应异常")
    rows = payload.get("data")
    require(
        payload.get("status") == 1 and isinstance(rows, list) and len(rows) == 100,
        f"{fund} {day} 申赎清单缺失或并非 100 只",
    )
    result = []
    for row in rows:
        require(
            isinstance(row, dict)
            and row.get("C_FUNDID") == fund
            and row.get("BUSI_DATE") == day.replace("-", "")
            and str(row.get("D_TRADINGDAY", ""))[:10] == day,
            f"{fund} {day} 申赎清单基金或日期不符",
        )
        ticker = row.get("C_STOCKCODE", "")
        prefix = MARKETS.get(row.get("C_EXCHANGE"))
        require(prefix and re.fullmatch("[0-9]{6}", ticker), f"{fund} {day} 未识别的证券或市场")
        result.append(prefix + ALIASES.get(ticker, ticker))
    require(len(set(result)) == 100, f"{fund} {day} 成份重复")
    return result


def _day(text):
    require(date.fromisoformat(text).isoformat() == text, f"无效日期 {text}")
    return text


def _valid_closes(rows, day):
    require(isinstance(rows, list) and rows, "日线为空")
    closes = []
    last = ""
    seen = False
    for row in rows:
        d = _day(row["day"])
        require(d > last, "日线重复或非升序")
        last = d
        if d > day:
            break
        seen = d == day
        vol = float(row["volume"])
        price = float(row["close"])
        require(
            math.isfinite(vol) and vol >= 0 and math.isfinite(price) and price >= 0,
            d + " 无效成交量或收盘价",
        )
        if vol > 0:
            require(price > 0, d + " 有成交但收盘价无效")
            closes.append((d, price))
    require(seen, day + " 当日行情缺失，不能将缺报当作停牌")
    if len(closes) < 200:
        require(len(rows) < LIMIT, "接口窗口不足 200 条有效观察，需补齐历史")
        return []  # Short history, e.g. a recent IPO
    if closes[-1][0] != day:
        return []  # Explicitly zero volume on this date
    return closes[-200:]


def _factors(js, code, day):
    # Parse the JSON object only, never execute JavaScript from the data provider.
    prefix = f"var {code}hfq="
    js = js.strip()
    require(js.startswith(prefix), "后复权因子标识不匹配")
    payload, _ = json.JSONDecoder().raw_decode(js[len(prefix) :].lstrip())
    events = payload["data"]
    require(events and int(payload["total"]) == len(events), "后复权因子不完整")
    factors = {}
    for row in events:
        d = _day(row["d"])
        if d > day:
            continue
        f = float(row["f"])
        require(math.isfinite(f) and f > 0 and d not in factors, d + " 后复权因子无效或重复")
        factors[d] = f
    return factors


def _above(closes, js, code):
    factors = _factors(js, code, closes[-1][0])
    dates = sorted(factors)
    require(dates and dates[0] <= closes[0][0], "后复权因子未覆盖窗口起点")
    values = [value * factors[dates[bisect_right(dates, d) - 1]] for d, value in closes]
    return values[-1] > math.fsum(values) / 200


def _stock(code, day):
    args = urlencode(dict(symbol=code, scale=240, ma="no", datalen=LIMIT))
    rows = json.loads(_fetch(BARS + "?" + args))
    closes = _valid_closes(rows, day)
    if not closes:
        if any(row["day"] == day and float(row["volume"]) > 0 for row in rows):
            # Confirm that a short history actually begins on the first trading
            # day. A truncated download must not masquerade as a new listing.
            events = _factors(_fetch(FACTORS.format(code)), code, day)
            events.pop("1900-01-01", None)
            require(
                events and min(events) == rows[0]["day"] and events[min(events)] == 1,
                "日线不足 200 条且无法核实上市首日",
            )
        return None
    return _above(closes, _fetch(FACTORS.format(code)), code)


def _measure(day):
    """Download a fresh same-day cross-section, returning (above, eligible) pairs."""
    groups = [_pcf(fund, day) for fund in FUNDS]
    votes = {}
    errors = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        tasks = {
            pool.submit(_stock, symbol, day): symbol for symbol in sorted(set().union(*groups))
        }
        for task in as_completed(tasks):
            symbol = tasks[task]
            try:
                votes[symbol] = task.result()
            except Exception as e:
                errors.append(f"{symbol} {e}")
    require(not errors, f"{day} 行情核验失败 {len(errors)} 只 · " + " / ".join(sorted(errors)[:5]))
    result = []
    for group, fund in zip(groups, FUNDS):
        good = [votes[t] for t in group if votes[t] is not None]
        require(good, f"{fund} {day} 无有效 200 日样本")
        result.append((sum(good), len(good)))
    return result


def _archived(day):
    """Only the exact requested date and only archived E Fund PCFs qualify."""
    path = DATA / "baskets.csv"
    if not path.exists():
        return None
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["交易日"] == day]
    if not rows or any(row["来源"] not in FUNDS for row in rows):
        return None
    for index, fund in zip(("CY", "HL"), FUNDS):
        tickers = {r["行情代码"] for r in rows if r["指数"] == index and r["来源"] == fund}
        require(len(tickers) == 100 and len(rows) == 200, day + " 归档清单异常")
    from cr18.signals import breadth as frozen

    stats = frozen(DATA)[day]
    return [stats["CY"], stats["HL"]]


def counts(day: str) -> dict[str, tuple[int, int]]:
    """For each contemporaneous PCF return the number above MA200 and eligible members."""
    now = datetime.now(CHINA)
    _day(day)
    require(
        day < now.date().isoformat() or (day == now.date().isoformat() and now.time() >= time(15)),
        day + " 尚无已完成的沪深收盘",
    )
    pairs = _archived(day) or _measure(day)
    return dict(CY=pairs[0], HL=pairs[1])


def breadth(day: str) -> tuple[float, float]:
    """Return the CY and HL fractions to nine decimals, in that order."""
    pairs = counts(day)
    return tuple(round(pairs[key][0] / pairs[key][1], 9) for key in ("CY", "HL"))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="按日期核算 CR18 两组 200 日宽度")
    parser.add_argument("day")
    d = parser.parse_args().day
    print(d, *breadth(d))
