"""CR18 daily index closes in index points, with explicit ChiNext provenance."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from http.client import HTTPException
import json
import math
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from cr18.portfolio import require
from .calendar_cn import sessions, trading

CHINEXT = ("399006", "399606")
CSI = ("000922", "H00922", "000688CNY01", "H00300")
CODES = CHINEXT + CSI
CN_URL = "https://www.cnindex.com.cn/market/market/getIndexDailyDataWithDataFormat"
CSI_URL = "https://www.csindex.com.cn/csindex-home/perf/index-perf"
QQ_URL = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"


def _get(url, referer):
    req = Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": referer})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=18) as response:
                obj = json.load(response)
            require(isinstance(obj, dict), "指数行情不是 JSON 对象")
            return obj
        except (OSError, HTTPException, ValueError) as exc:
            if attempt == 2:
                raise ValueError(f"指数行情读取失败 {url} · {exc}") from exc
            time.sleep(2**attempt)


def _points(code, rows, days):
    """All three providers supply unscaled closes. Never fill or rebase them."""
    result = {}
    allowed = set(days)
    for day, value in rows:
        require(day in allowed and day not in result, f"{code} 日期异常或重复 {day}")
        require(
            isinstance(value, (str, float, int)) and not isinstance(value, bool),
            f"{code} {day} 收盘点位缺失",
        )
        close = float(value)
        require(math.isfinite(close) and close > 0, f"{code} {day} 收盘点位无效")
        result[day] = close
    return result


def _official(code, days):
    start, end = days[0], days[-1]
    if code in CHINEXT:
        query = urlencode(dict(indexCode=code, startDate=start, endDate=end, frequency="day"))
        obj = _get(CN_URL + "?" + query, "https://www.cnindex.com.cn/")
        require(obj.get("code") == 200, f"{code} 国证请求失败")
        header = obj["data"]
        require(header["indexCode"] == code, f"{code} 国证代码不匹配")
        fields = header["item"]
        require(
            fields.count("timestamp") == fields.count("close") == 1, f"{code} 国证日线字段异常"
        )
        stamp, close = fields.index("timestamp"), fields.index("close")
        bars = header["data"]
        require(isinstance(bars, list) and obj["total"] == len(bars), f"{code} 国证日线不完整")
        points = _points(code, ((bar[stamp], bar[close]) for bar in bars), days)
        # Only the last close may still be pending. Never backfill an older gap.
        require(set(points) >= set(days[:-1]), f"{code} 国证历史日线缺交易日")
        return points

    query = urlencode(
        dict(indexCode=code, startDate=start.replace("-", ""), endDate=end.replace("-", ""))
    )
    obj = _get(CSI_URL + "?" + query, "https://www.csindex.com.cn/")
    require(obj.get("code") == "200" and obj.get("success") is True, f"{code} 中证请求失败")
    bars = obj["data"]
    require(
        isinstance(bars, list) and all(bar["indexCode"] == code for bar in bars),
        f"{code} 中证代码不匹配",
    )
    stamps = {day.replace("-", ""): day for day in days}
    points = _points(code, ((stamps.get(bar["tradeDate"]), bar["close"]) for bar in bars), days)
    require(len(points) == len(days), f"{code} 中证日线缺交易日")
    return points


def _provisional(code, prior, end, previous):
    # Unadjusted daily bars. The quote snapshot can belong to a different day.
    symbol = "sz" + code
    url = f"{QQ_URL}?param={symbol},day,{prior},{end},10,"
    obj = _get(url, "https://gu.qq.com/")
    require(obj.get("code") == 0, f"{code} 腾讯请求失败")
    bars = obj["data"][symbol]["day"]
    points = _points(code, ((bar[0], bar[2]) for bar in bars), [prior, end])
    require(len(points) == 2, f"{code} 腾讯日线缺少收盘或复核日")
    require(abs(points[prior] - previous) <= 0.0051, f"{code} 腾讯与国证前收盘不符")
    return points[end]


def fetch_with_sources(start: str, end: str) -> tuple[dict[str, dict[str, float]], dict[str, str]]:
    """Inclusive session range. Source labels refer only to the two ChiNext indices.

    A final 'tencent' day means at least one ChiNext close is provisional.
    The caller should re-fetch that day before publishing the following session.
    """
    days = sessions(start, end)
    require(days and days[0] == start and days[-1] == end, "指数区间首尾须为交易日")
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {code: pool.submit(_official, code, days) for code in CODES}
        prices = {code: job.result() for code, job in jobs.items()}
        sources = dict.fromkeys(days, "cnindex")
        missing = [code for code in CHINEXT if end not in prices[code]]
        if missing:
            if len(days) > 1:
                prior = days[-2]
            else:
                # Even a one-day query requires an independently verified overlap.
                day = date.fromisoformat(end) - timedelta(days=1)
                while not trading(day):
                    day -= timedelta(days=1)
                prior = day.isoformat()
                for code in missing:
                    prices[code].update(_official(code, [prior, end]))
                missing = [code for code in missing if end not in prices[code]]
            jobs = {
                code: pool.submit(_provisional, code, prior, end, prices[code][prior])
                for code in missing
            }
            for code, job in jobs.items():
                prices[code][end] = job.result()
                sources[end] = "tencent"

    for code in CODES:
        for a, b in zip(days, days[1:]):
            require(
                0.70 <= prices[code][b] / prices[code][a] <= 1.30, f"{code} {b} 指数单位或涨跌异常"
            )
    rows = {day: {code: prices[code][day] for code in CODES} for day in days}
    return rows, sources


def fetch_indices(start: str, end: str) -> dict[str, dict[str, float]]:
    return fetch_with_sources(start, end)[0]
