"""Render docs/assets/cr18.svg using every daily account and benchmark mark."""
import argparse
import json
from datetime import date
from math import floor, ceil
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
HERO = HERE.parent / "docs" / "assets" / "cr18.svg"
INK, MUTED, MESH = "#152f36", "#536e73", "#dce6e5"
ACTIVE, INDEX = "#007866", "#7854a7"


def read_snapshot():
    source = (HERE / "snapshot.js").read_text(encoding="utf-8")
    data = json.loads(source.split("const CR18 = ", 1)[1].strip().removesuffix(";"))
    return data["account"]


def drawdown(values):
    peak = values[0]
    result = []
    for value in values:
        peak = max(peak, value)
        result.append(value / peak - 1)
    return result


def render(account):
    """The two panels have identical calendar-date axes and distinct y scales."""
    dates = [date.fromisoformat(r[0]) for r in account]
    start, end = dates[0], dates[-1]
    elapsed = (end - start).days
    nav = [[row[k] / account[0][k] for row in account] for k in (1, 2)]
    dd = [drawdown(v) for v in nav]
    colors = (ACTIVE, INDEX)
    series = ("进取增强 V3", "沪深300全收益")
    year = [v[-1] ** (365.25 / elapsed) - 1 for v in nav]
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="554" '
        'viewBox="0 0 1000 554" role="img" aria-labelledby="title desc">',
        '<title id="title">CR18 进取增强 V3 与沪深300全收益的历史净值和回撤</title>',
        f'<desc id="desc">{start} 至 {end}，共 {len(account)} 个交易日。'
        f'组合年化 {year[0]:.2%}，最大回撤 {min(dd[0]):.2%}。'
        f'基准年化 {year[1]:.2%}，最大回撤 {min(dd[1]):.2%}。历史模拟，非实盘。</desc>',
        '<rect width="1000" height="554" rx="20" fill="#fbfdfc"/>',
        '<rect x=".5" y=".5" width="999" height="553" rx="20" fill="none" stroke="#d1e0dd"/>',
        '<g font-family="Inter, Arial, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">',
    ]

    def text(x, y, value, size=16, color=MUTED, anchor="start", weight=400):
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" fill="{color}" text-anchor="{anchor}" '
                   f'font-size="{size}" font-weight="{weight}">{escape(str(value))}</text>')

    def line(x, y, x2, y2, color=MESH, thickness=1, dash=""):
        out.append(f'<path d="M{x:.1f} {y:.1f}L{x2:.1f} {y2:.1f}" fill="none" '
                   f'stroke="{color}" stroke-width="{thickness}"{dash}/>')

    # The mark matches the dashboard masthead. No fonts, style sheets or scripts are fetched.
    out.append('<g transform="translate(28 23)"><rect width="36" height="36" rx="11" fill="#007866"/>'
               '<path d="M8 16V9h7M21 27h7v-7M8 25l7-8 5 3 8-10" stroke="#ffffff" fill="none" '
               'stroke-linejoin="round" stroke-linecap="round" stroke-width="2.8"/></g>')
    text(78, 51, "CR18", 29, INK, weight=700)
    text(171, 50, "进取增强 V3", 25, INK, weight=650)
    text(970, 48, f"全账户回测    {start}  —  {end}", 18, anchor="end")
    out.append('<rect x="27" y="78" width="946" height="98" rx="12" fill="#eff6f3"/>')
    for x, label in [(510, "期末净值"), (730, "年化收益"), (945, "最大回撤")]:
        text(x, 100, label, 16, anchor="end")
    text(51, 100, f"{len(account):,} 个交易日")
    for k in range(2):
        y = 130 + 32 * k
        color = colors[k]
        line(51, y - 6, 85, y - 6, color, 3, ' stroke-dasharray="7 4"' if k else "")
        text(97, y, series[k], 19, color, weight=650)
        for x, value in [(510, f"{nav[k][-1]:.3f}"), (730, f"{year[k]:.2%}"),
                         (945, f"{min(dd[k]):.2%}")]:
            text(x, y, value.replace("-", "−"), 22, color, "end", 600)

    left, right = 87, 958

    def x_coord(d):
        return left + (right - left) * (d - start).days / elapsed

    xs = [x_coord(d) for d in dates]
    ticks = [date(y, 1, 1) for y in range(start.year + 1, end.year + 1)]
    for day in ticks:
        x = x_coord(day)
        text(x, 509, day.year, 16, anchor="middle")
    nav_lower = floor(min(map(min, nav)) * 2) / 2
    nav_upper = ceil(max(map(max, nav)) * 2) / 2
    draw_lower = floor(min(map(min, dd)) * 5) / 5

    def panel(label, data, top, bottom, lo, hi, step, percent=False):
        def y_coord(value):
            return bottom - (bottom - top) * (value - lo) / (hi - lo)

        text(30, top - 14, label, 17, INK, weight=600)
        for day in ticks:
            x = x_coord(day)
            line(x, top, x, bottom)
        for i in range(round((hi-lo) / step) + 1):
            v = lo + i * step
            y = y_coord(v)
            baseline = abs(v - (0 if percent else 1)) < 1e-9
            line(left, y, right, y, "#a4bcb5" if baseline else MESH)
            label = f"{v:.0%}".replace("-", "−") if percent else f"{v:.1f}"
            text(left - 12, y + 5, label, 15, anchor="end")
        for k in (1, 0):
            path = "M" + "L".join(f"{x:.2f} {y_coord(v):.2f}" for x, v in zip(xs, data[k]))
            if percent:
                out.append(f'<path d="{path}L{right} {top}H{left}Z" fill="{colors[k]}" opacity=".085"/>')
            dash = ' stroke-dasharray="7 3"' if k else ""
            out.append(f'<path d="{path}" fill="none" stroke="{colors[k]}" '
                       f'stroke-width="{1.9 if k else 2.25}" stroke-linejoin="round"{dash}/>')
            out.append(f'<circle cx="{right}" cy="{y_coord(data[k][-1]):.2f}" r="4.2" '
                       f'fill="{colors[k]}" stroke="#fbfdfc" stroke-width="1.4"/>')

    panel("累计净值", nav, 215, 360, nav_lower, nav_upper, .5)
    panel("回撤", dd, 401, 485, draw_lower, 0, .2, True)
    text(30, 535, "起点净值为 1  ·  组合按单边 0.10% 计费，首次建仓免收", 15)
    text(970, 535, "历史模拟，不代表未来收益", 15, anchor="end")
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="从本地看板快照绘制 README 图表")
    parser.add_argument("--check", action="store_true", help="检查文件是否为当前快照版本")
    args = parser.parse_args()
    image = render(read_snapshot())
    if args.check:
        if HERO.read_text(encoding="utf-8") != image:
            raise SystemExit("头图需要更新")
        print("头图与回测快照一致")
    else:
        HERO.write_text(image, encoding="utf-8")
        print("已写入 docs/assets/cr18.svg")
