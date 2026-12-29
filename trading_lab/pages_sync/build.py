"""Bundle each staged dashboard and its versioned assets into one HTML response."""

import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import re


# The current CR18 is at the GitHub Pages root. Its /cr18/ is a redirect.
SOURCES = {"gr50": "gr50", "cr18": "", "ur30": "ur30"}
LINKS = {
    "gr50": {"../": "/cr18/", "../ur30/": "/ur30/"},
    "cr18": {"gr50/": "/", "ur30/": "/ur30/"},
    "ur30": {"../gr50/": "/", "../": "/cr18/"},
}
MIME = {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}
RESOURCE = re.compile(
    r"""(\s(?:src|href)\s*=\s*)(["'])(?:\./)?([\w.-]+\.(?:js|css|svg))(?:\?v=([a-f0-9]+))?\2""",
    re.I,
)
MOBILE = """<style>
@media(max-width:480px){.top{column-gap:12px}.top nav:last-child{white-space:nowrap}}
@media(max-width:360px){.top p.brand{font-size:0}.top .brand b{font-size:18px}.top nav:last-child{gap:8px}}
</style>"""


def read_public(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError(f"Missing or linked file {path.name}")
    raw = path.read_bytes()
    if not raw.strip():
        raise ValueError(f"Empty file {path.name}")
    return raw


def bundle(folder, board, release):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Missing or linked board directory")
    html = read_public(folder / "index.html").decode("utf-8")
    marker = f'<meta name="boards-release" content="{release}/{board}">'
    html, heads = re.subn(r"<head\s*>", lambda m: m[0] + "\n" + marker, html, flags=re.I)
    html, ends = re.subn(r"</head\s*>", MOBILE + "\n</head>", html, flags=re.I)
    if heads != 1 or ends != 1:
        raise ValueError("Expected one HTML head")

    for old, new in LINKS[board].items():
        html, count = re.subn(r"""(\shref\s*=\s*)(["'])""" + re.escape(old) + r"\2",
                              lambda m: f'{m[1]}"{new}"', html, flags=re.I)
        if not count:
            raise ValueError(f"Missing dashboard link {old}")

    # Only use files already approved and staged next to this page, never subdirectories.
    files = {p.name: p for p in folder.iterdir() if p.suffix in MIME and not p.is_symlink() and p.is_file()}
    required = {"mark.svg", "style.css", "data.js", "app.js"}
    if board == "cr18":
        required.update({"charts.js", "views.js"})
    seen = set()

    def embed(match):
        attr, _, name, version = match.groups()
        if name not in files or name in seen:
            raise ValueError(f"Missing or duplicate resource {name}")
        path = files[name]
        raw = read_public(path)
        if version and version != sha256(raw).hexdigest()[:10]:
            raise ValueError(f"Version mismatched reference to {name}")
        seen.add(name)
        data = f"data:{MIME[path.suffix]};charset=utf-8;base64," + base64.b64encode(raw).decode("ascii")
        return f'{attr}"{data}"'

    # A single pass preserves defer order and never scans the encoded data again.
    html = RESOURCE.sub(embed, html)
    if required - seen:
        raise ValueError(f"Missing required references {sorted(required - seen)}")
    return html.encode("utf-8")


def build(stage, release):
    if not re.fullmatch(r"[0-9]+-[0-9]+", release):
        raise ValueError("Expected run ID and attempt, e.g. 12345-1")
    output = stage / "boards-v1"
    output.mkdir()
    boards = {}
    for board, source in SOURCES.items():
        try:
            page = bundle(stage / source, board, release)
        except (OSError, ValueError) as error:
            print(f"::warning::Skipping {board.upper()} bundle. {error}")
            continue
        (output / f"{board}.html").write_bytes(page)
        boards[board] = sha256(page).hexdigest()
    manifest = {"release": release, "boards": boards}
    (output / "manifest.json").write_text(json.dumps(manifest) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("release")
    args = parser.parse_args()
    build(args.stage, args.release)
