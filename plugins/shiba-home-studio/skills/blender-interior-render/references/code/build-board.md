# `build_board.py`

Save the code block below as `build_board.py` in your tools folder (see Prepare the tools in SKILL.md). Copy it exactly: it is 79 lines long. It makes a mood board HTML page from the renders. It reads `styles.json` from the same folder.

```python
"""Build a one-page mood board (HTML) comparing the rendered styles.

Call build() with the renders folder and a new HTML file path. Optional:
styles (defaults to styles.json next to this file), title, and embed=True to
put the pictures inside the page so it can be sent as one file. Without embed
the pictures are linked by relative path, so keep the page next to the folder.

For each style in styles.json with at least one picture in the folder (PNG
files named style key, dash, camera, as render_room.py writes them), the page
shows the pictures, the palette, materials, furniture and lighting notes.
"""
import base64
import html
import json
import os
from pathlib import Path

DEFAULT_STYLES = Path(__file__).with_name("styles.json")
PICTURE_TYPE = "png"  # render_room.py writes PNG pictures
CSS = """
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,sans-serif;color:#2b2a27;background:#f6f4ef}
main{max-width:1100px;margin:0 auto;padding:32px 20px 60px}h1{margin:0 0 4px}p.lead{color:#77736b;margin:0 0 24px}
nav{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:28px}
nav a{padding:6px 12px;border:1px solid #e4e0d8;border-radius:999px;background:#fff;color:#2b2a27;text-decoration:none}
nav a:hover{background:#efeae2}nav a:active{background:#e5ddd1}nav a:focus-visible{outline:2px solid #b5613a;outline-offset:2px}
section{background:#fff;border:1px solid #e4e0d8;border-radius:16px;padding:20px;margin-bottom:24px}
section h2{margin:0}.tag{color:#77736b;margin:2px 0 14px}
.pics{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin-bottom:14px}
.pics img{width:100%;aspect-ratio:3/2;object-fit:cover;border-radius:10px;display:block}
.sw{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:12px}.sw div{text-align:center;font-size:12px;color:#77736b}
.sw span{display:block;width:56px;height:56px;border-radius:10px;border:1px solid rgba(0,0,0,.08);margin-bottom:4px}
dl{display:grid;grid-template-columns:110px 1fr;gap:4px 12px;margin:0}dt{color:#77736b}dd{margin:0}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:12px;overflow:hidden;margin-bottom:28px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #e4e0d8;vertical-align:top}th{font-size:13px;color:#77736b}
"""
LEAD = "Same layout, different styles. Pictures are quick Blender renders, so treat colours as a guide."


def tag(name, body=None, **attrs):
    """One HTML element, with escaped attribute values. Body None makes an empty tag like img."""
    a = "".join(" " + k + "='" + html.escape(str(v), quote=True) + "'" for k, v in attrs.items())
    return "<" + name + a + ">" + ("" if body is None else body + "</" + name + ">")


def picture_src(path, embed, out_dir):
    if embed:
        return "data:image/" + PICTURE_TYPE + ";base64," + base64.b64encode(path.read_bytes()).decode()
    return Path(os.path.relpath(path, out_dir)).as_posix()


def build(renders, out, styles=None, title="Style board", embed=False):
    renders, out = Path(renders), Path(out)
    styles = json.loads(Path(styles or DEFAULT_STYLES).read_text(encoding="utf-8"))
    out_dir = out.resolve().parent
    e = html.escape
    nav, rows, cards = [], [], []
    for key, st in styles.items():
        pics = [p for p in renders.iterdir() if p.name.startswith(key + "-") and p.suffix == "." + PICTURE_TYPE]
        pics.sort(key=lambda p: ("flat" in p.stem, "evening" in p.stem, p.stem))
        if not pics:
            continue
        label = st["label"]
        nav.append(tag("a", e(label), href="#" + key))
        rows.append(tag("tr", tag("td", tag("a", e(label), href="#" + key)) + tag("td", e(st["tagline"])) + tag("td", e(st["lighting"]))))
        imgs = "".join(tag("img", src=picture_src(p, embed, out_dir), alt=label + " " + p.stem[len(key) + 1:].replace("-", " "),
                           loading="lazy") for p in pics)
        sw = "".join(tag("div", tag("span", "", style="background:#" + c) + e(n)) for n, c in st["palette"])
        notes = "".join(tag("dt", t) + tag("dd", e(st[k])) for t, k in (("Materials", "materials"), ("Furniture", "furniture"), ("Lighting", "lighting")))
        cards.append(tag("section", tag("h2", e(label)) + tag("p", e(st["tagline"]), **{"class": "tag"})
                         + tag("div", imgs, **{"class": "pics"}) + tag("div", sw, **{"class": "sw"}) + tag("dl", notes), id=key))
    if not cards:
        raise ValueError("No renders found in " + str(renders) + ". Expected PNG files named like japandi-living.")
    head = ("<meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            + tag("title", e(title)) + tag("style", CSS))
    table = tag("table", tag("tr", tag("th", "Style") + tag("th", "Feel") + tag("th", "Lighting")) + "".join(rows))
    body = tag("main", tag("h1", e(title)) + tag("p", LEAD, **{"class": "lead"}) + tag("nav", "".join(nav)) + table + "".join(cards))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("<!doctype html>" + tag("html", tag("head", head) + tag("body", body), lang="en"), encoding="utf-8")
    return str(out)
```
