"""Build the six-page print edition and two figures from docs/strategy.md and build/.

Optional tooling: Pandoc, Python Playwright, Chromium and Noto Sans CJK SC.
Use --figures-only to regenerate just the two figures with the standard library.
"""
import argparse
import csv
import shutil
import subprocess
import base64
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"
INK, MUTED, GRID, TEAL = "#112e48", "#546d80", "#dbe5ea", "#007968"


def read(file):
    with (ROOT/"build"/file).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))[1:]


def start(h, title):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{h}" viewBox="0 0 960 {h}" '
            f'font-family="Arial, Noto Sans CJK SC, sans-serif" font-size="17" fill="{MUTED}">',
            f'<title>{title}</title><rect width="100%" height="100%" rx="12" fill="#f3f7f9"/>']


def label(x,y,value,color=MUTED,anchor="start"):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}">{value}</text>'


def nav_chart():
    s = start(344, "V3 和沪深 300 全收益指数的历史净值，首日归一为 1")
    nav = read("nav.csv")
    x = lambda i: 54 + i*800/(len(nav)-1)
    y = lambda value: 299 - (value-.5)*103
    s += [label(23,32,"累计净值  /  2021.08 – 2026.12",INK),
          label(580,32,"●  CR18 V3",TEAL), label(720,32,"◆  沪深 300 全收益",INK)]
    for tick in (.5,1,1.5,2,2.5):
        s += [label(44,y(tick)+6,f"{tick:.1f}",anchor="end"),
              f'<path d="M54 {y(tick)}H854" stroke="{GRID}"/>']
    for i,r in enumerate(nav):
        if i and r[0][:4]!=nav[i-1][0][:4]:
            s.append(label(round(x(i)),327,r[0][:4],anchor="middle"))
    for col, color, dash in [(2,INK,'stroke-dasharray="6 3"'),(1,TEAL,"")]:
        line = " ".join(f"{x(i):.1f},{y(float(r[col])):.1f}" for i,r in enumerate(nav))
        end = float(nav[-1][col])
        s += [f'<polyline points="{line}" stroke="{color}" stroke-width="2.6" {dash} fill="none"/>',
              f'<circle cx="854" cy="{y(end)}" r="4" fill="{color}"/>',
              label(867,y(end)+6,f"{end:.3f}",color)]
    (ASSETS/"nav.svg").write_text("\n".join(s+["</svg>"]), encoding="utf-8")


def portfolio_chart():
    s = start(286, "每月最后可用收盘时点的账户权重")
    rows = read("daily.csv")
    monthly = [r for i,r in enumerate(rows) if i+1==len(rows) or r[0][:7]!=rows[i+1][0][:7]]
    colors = ["#1674c5","#7b5abb","#d68730","#62b8ad"]
    for i,name in enumerate(["创业板指","科创50","上证红利","现金等价物"]):
        x = 62+i*206
        s += [f'<rect x="{x}" y="17" width="15" height="15" rx="3" fill="{colors[i]}"/>',
              label(x+24,31,name,INK)]
    for tick in (0,50,100):
        s.append(label(54,246-tick*1.85,f"{tick}%",anchor="end"))
    bar = 875 / len(monthly)
    for i, row in enumerate(monthly):
        x, bottom = 64+i*bar, 240
        if not i or row[0][:4] != monthly[i-1][0][:4]:
            s.append(label(round(x),267,row[0][:4]))
        for col, color in zip((4,5,2,3), colors):
            height = float(row[col][:-1])*1.85
            bottom -= height
            s.append(f'<rect x="{x:.2f}" y="{bottom:.2f}" width="{bar-1.7:.2f}" '
                     f'height="{height:.2f}" fill="{color}"/>')
    (ASSETS/"allocation.svg").write_text("\n".join(s+["</svg>"]), encoding="utf-8")


def print_edition():
    from playwright.sync_api import sync_playwright
    md = (DOCS/"strategy.md").read_text(encoding="utf-8")
    sections = md.split("\n## ")
    labels = ["组合总览", "月度预算", "成长轮动", "每日择时", "风险检验", "运行与复算"]
    assert len(sections) == len(labels)
    css = (ROOT/"tools"/"print.css").read_text(encoding="utf-8")
    html = f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>CR18 V3 进取增强 · 策略手册</title><style>{css}</style><body>'
    for i, (section, name) in enumerate(zip(sections, labels), 1):
        text = section if i == 1 else "## "+section
        body = subprocess.run(["pandoc","-f","gfm","-t","html","--no-highlight"], input=text,
                              capture_output=True, check=True, text=True).stdout
        for asset in ("allocation.svg", "nav.svg"):
            data = base64.b64encode((ASSETS/asset).read_bytes()).decode("ascii")
            body = body.replace(f'src="assets/{asset}"', f'src="data:image/svg+xml;base64,{data}"')
        header = f'<header><b>CR18</b>　/　V3　<span>{i:02d}　 {name}</span></header>'
        footer = f'<footer>中国轮动 18　 · 　历史模拟　 /　 2026.12.25<span>{i:02d}　/　06</span></footer>'
        html += f'<section>{header}<main>{body}</main>{footer}</section>'
    with sync_playwright() as pl:
        browser = pl.chromium.launch(executable_path=shutil.which("chromium"), headless=True)
        page = browser.new_page(offline=True)
        page.set_content(html+"</body></html>")
        page.emulate_media(media="print")
        page.evaluate("document.fonts.ready")
        assert page.evaluate("Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)")
        gaps = page.evaluate("""Array.from(document.querySelectorAll('section')).map(s =>
          s.querySelector('footer').getBoundingClientRect().top -
          s.querySelector('main').getBoundingClientRect().bottom)""")
        print("Clearance above page footers in px", gaps)
        assert min(gaps) > 8, "Content overlaps a footer"
        page.pdf(path=str(DOCS/"CR18-V3.pdf"), print_background=True, prefer_css_page_size=True)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--figures-only", action="store_true")
    args = parser.parse_args()
    nav_chart()
    portfolio_chart()
    if not args.figures_only:
        print_edition()
