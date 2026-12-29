import base64
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import tempfile
import unittest

if __package__:
    from .build import build
else:
    from build import build


class BundleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.stage = Path(temp.name)
        self.out = self.stage / "boards-v1"

    def page(self, board, links):
        folder = self.stage if board == "cr18" else self.stage / board
        folder.mkdir(exist_ok=True)
        scripts = ["data.js", "app.js"]
        if board == "cr18":
            scripts[1:1] = ["charts.js", "views.js"]
        html = '<!doctype html><head>\n<link rel="icon" href="mark.svg">'
        (folder / "mark.svg").write_text("<svg/>")
        for name in ["style.css"] + scripts:
            raw = f"/* {board} 中文 {name} */".encode()
            (folder / name).write_bytes(raw)
            url = f"{name}?v={sha256(raw).hexdigest()[:10]}"
            if name == "style.css":
                html += f'<link rel="stylesheet" href="{url}">'
            else:
                html += f'<script defer src = "{url}"></script>'
        html += '</head><body><a href="#top">top</a><a href="https://example.org/">docs</a>'
        html += "".join(f"<a href='{link}'>链接</a>" for link in links)
        (folder / "index.html").write_text(html + "</body>", encoding="utf-8")
        return [(folder / name).read_bytes() for name in scripts]

    def publish(self):
        logs = StringIO()
        with redirect_stdout(logs):
            build(self.stage, "52430439843-1")
        self.logs = logs.getvalue()
        manifest = json.loads((self.out / "manifest.json").read_bytes())
        self.assertEqual(manifest["release"], "52430439843-1")
        return manifest["boards"]

    def test_all_pages(self):
        expected = {
            "gr50": self.page("gr50", ["../", "../ur30/", "../"]),
            "cr18": self.page("cr18", ["gr50/", "ur30/"]),
            "ur30": self.page("ur30", ["../gr50/", "../"] * 2),
        }
        (self.stage / "private.txt").write_text("private")
        boards = self.publish()
        self.assertEqual(boards.keys(), expected.keys())
        self.assertEqual(self.logs, "")
        for board, scripts in expected.items():
            raw = (self.out / f"{board}.html").read_bytes()
            self.assertEqual(boards[board], sha256(raw).hexdigest())
            html = raw.decode()
            self.assertIn(f'<meta name="boards-release" content="52430439843-1/{board}">', html[:256])
            self.assertIn('href="#top"', html)
            self.assertIn('href="https://example.org/"', html)
            self.assertIn("@media(max-width:480px)", html)
            self.assertIn("data:image/svg+xml;", html)
            self.assertIn("data:text/css;", html)
            self.assertNotIn("?v=", html)
            self.assertNotIn("sync-note", html)
            script_urls = re.findall(r'<script defer src = "data:text/javascript;[^,]+,([^"]+)"', html)
            self.assertEqual([base64.b64decode(s) for s in script_urls], scripts)
            targets = re.findall(r'<a href="(/[^"]*)"', html)
            self.assertEqual(targets, {
                "gr50": ["/cr18/", "/ur30/", "/cr18/"],
                "cr18": ["/", "/ur30/"],
                "ur30": ["/", "/cr18/"] * 2,
            }[board])

    def test_missing_and_empty(self):
        self.page("cr18", ["gr50/", "ur30/"])
        self.page("ur30", ["../", "../gr50/"])
        (self.stage / "ur30" / "data.js").write_bytes(b"  \n")
        self.assertEqual(set(self.publish()), {"cr18"})
        self.assertEqual(self.logs.count("::warning::"), 2)
        self.assertEqual({p.name for p in self.out.iterdir()}, {"cr18.html", "manifest.json"})

    def test_new_staged_asset(self):
        self.page("gr50", ["../", "../ur30/"])
        folder = self.stage / "gr50"
        script = b"/* new graph */"
        (folder / "new-chart.js").write_bytes(script)
        (folder / "unreferenced.js").write_bytes(b"not linked")
        version = sha256(script).hexdigest()[:10]
        tag = f'<script defer src="new-chart.js?v={version}"></script>'
        page = folder / "index.html"
        page.write_text(page.read_text().replace("</head>", tag + "</head>"))
        self.assertEqual(set(self.publish()), {"gr50"})
        html = (self.out / "gr50.html").read_bytes()
        self.assertIn(base64.b64encode(script), html)
        self.assertNotIn(base64.b64encode(b"not linked"), html)

    def test_mixed_versions_and_invalid_release(self):
        self.page("gr50", ["../", "../ur30/"])
        (self.stage / "gr50" / "app.js").write_bytes(b"other version")
        with self.assertRaises(ValueError):
            build(self.stage, "invalid")
        self.assertEqual(self.publish(), {})
        self.assertIn("mismatched reference to app.js", self.logs)


if __name__ == "__main__":
    unittest.main()
