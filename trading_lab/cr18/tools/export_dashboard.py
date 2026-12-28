"""Pack local CSS and scripts into a portable dashboard without a server."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "dashboard"


def bundle():
    html = (DASH / "index.html").read_text(encoding="utf-8")
    css = r'<link rel="stylesheet" href="\./([\w.-]+\.css)">'
    scripts = r'<script defer src="\./([\w.-]+\.js)"></script>'
    html = re.sub(css, lambda m: "<style>"+(DASH/m[1]).read_text(encoding="utf-8")+"</style>", html)
    inline = []
    for name in re.findall(scripts, html):
        source = (DASH / name).read_text(encoding="utf-8")
        if "</script" in source.lower():
            raise ValueError(f"脚本包含 HTML 结束标记 {name}")
        inline.append("<script>\n"+source+"\n</script>")
    html = re.sub(scripts, "", html)
    if not inline or '/snapshot.js' in html or 'rel="stylesheet"' in html:
        raise ValueError("本地资源不完整")
    return html.replace("</body>", "\n".join(inline)+"\n</body>")


if __name__ == "__main__":
    destination = ROOT / "build" / "CR18-V3.html"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(bundle(), encoding="utf-8")
    print(destination)
