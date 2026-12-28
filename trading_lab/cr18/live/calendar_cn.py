"""Shanghai/Shenzhen sessions. Keep the published calendars available offline."""

import calendar
import json
import time
from datetime import date, timedelta
from functools import lru_cache
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from cr18.portfolio import require

CN = ZoneInfo("Asia/Shanghai")
DAY = timedelta(days=1)
# Annual closure notices, including weekends inside longer closures:
# https://www.sse.com.cn/disclosure/dealinstruc/closed/c/c_20251222_10802510.shtml
# https://www.sse.com.cn/disclosure/announcement/general/c/c_20261223_10841920.shtml
HOLIDAYS = {
    2026: [(1, 1, 3), (2, 15, 23), (4, 4, 6), (5, 1, 5), (6, 19, 21), (9, 25, 27), (10, 1, 7)],
    2027: [(1, 1, 3), (2, 5, 13), (4, 3, 5), (5, 1, 5), (6, 9, 9), (9, 15, 15), (10, 1, 7)],
}


def decode_month(year, month, result):
    """An empty, truncated or not-yet-published month must not look like a holiday."""
    expected = {date(year, month, d) for d in range(1, calendar.monthrange(year, month)[1] + 1)}
    rows = result["data"]
    dates = [date.fromisoformat(r["jyrq"]) for r in rows]
    require(len(dates) == len(expected) and set(dates) == expected, "深交所交易日历不完整")
    require(all(r["jybz"] in ("1", "0") for r in rows), "未知开市标记")
    trading = {d for d, row in zip(dates, rows) if row["jybz"] == "1"}
    require(8 <= len(trading) <= 23 and all(d.weekday() < 5 for d in trading), "开市日期无效")
    if month in (1, 5, 10):
        require(date(year, month, 1) not in trading, "节假日标记错误")
    return trading


@lru_cache(maxsize=128)
def remote_month(year, month):
    url = (
        "https://www.szse.cn/api/report/exchange/onepersistenthour/monthList"
        f"?month={year:04d}-{month:02d}"
    )
    req = Request(url, headers={"Referer": "https://www.szse.cn/", "User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=18) as stream:
                return decode_month(year, month, json.load(stream))
        except (OSError, KeyError, ValueError, TypeError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def trading(day):
    if day.weekday() >= 5:
        return False
    if day.year in HOLIDAYS:
        return not any(m == day.month and lo <= day.day <= hi for m, lo, hi in HOLIDAYS[day.year])
    return day in remote_month(day.year, day.month)


def latest(now):
    """Only closes at or before 15:00 Shanghai time are eligible."""
    require(now.tzinfo is not None, "须提供带时区的时间")
    local = now.astimezone(CN)
    day = local.date() - (DAY if local.hour < 15 else timedelta())
    while not trading(day):
        day -= DAY
    return day.isoformat()


def following(stamp):
    day = date.fromisoformat(stamp) + DAY
    while not trading(day):
        day += DAY
    return day.isoformat()


def sessions(start, end):
    day, until = map(date.fromisoformat, (start, end))
    require(day <= until, "截止交易日早于上一次有效收盘")
    result = []
    while day <= until:
        if trading(day):
            result.append(day.isoformat())
        day += DAY
    return result
