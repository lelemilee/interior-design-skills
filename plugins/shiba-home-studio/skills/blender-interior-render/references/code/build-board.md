# `build_board.py`

Save the code block below as `build_board.py` in your tools folder (see Set up the tools in SKILL.md). Copy it exactly: it is 87 lines long. It makes a mood board HTML page from the renders. It reads `styles.json` from the same folder.

```python
"""Build a one-page mood board (HTML) comparing the rendered styles.

Options: --renders (pictures folder), --out (new HTML file), --styles
(defaults to styles.json next to this file), --title and --embed.

For each style in styles.json that has at least one picture in --renders
(PNG pictures named style key, dash, camera, as render_room.py writes them), the page shows
the pictures, the palette, materials, furniture and lighting notes.
Pictures are linked by relative path, so keep board.html next to the folder
or pass --embed to put them inside the file.
"""
import argparse
import base64
import glob
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PICTURE_TYPE = "png"  # render_room.py writes PNG pictures
CSS = """
:root{--ink:#2b2a27;--muted:#77736b;--line:#e4e0d8;--bg:#f6f4ef}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:1100px;margin:0 auto;padding:32px 20px 60px}h1{margin:0 0 4px}p.lead{color:var(--muted);margin:0 0 24px}
nav{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:28px}
nav a{padding:6px 12px;border:1px solid var(--line);border-radius:999px;background:#fff;color:var(--ink);text-decoration:none}
nav a:hover{background:#efeae2}nav a:active{background:#e5ddd1}nav a:focus-visible{outline:2px solid #b5613a;outline-offset:2px}
section{background:#fff;border:1px solid var(--line);border-radius:16px;padding:20px;margin-bottom:24px}
section h2{margin:0}.tag{color:var(--muted);margin:2px 0 14px}
.pics{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin-bottom:14px}
.pics img{width:100%;aspect-ratio:3/2;object-fit:cover;border-radius:10px;display:block}
.sw{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:12px}.sw div{text-align:center;font-size:12px;color:var(--muted)}
.sw span{display:block;width:56px;height:56px;border-radius:10px;border:1px solid rgba(0,0,0,.08);margin-bottom:4px}
dl{display:grid;grid-template-columns:110px 1fr;gap:4px 12px;margin:0}dt{color:var(--muted)}dd{margin:0}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:12px;overflow:hidden;margin-bottom:28px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:13px;color:var(--muted)}
"""


def img_src(path, embed, out_dir):
    if embed:
        with open(path, "rb") as fh:
            return f"data:image/{PICTURE_TYPE};base64," + base64.b64encode(fh.read()).decode()
    return os.path.relpath(path, out_dir).replace(os.sep, "/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--renders", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--styles", default=os.path.join(HERE, "styles.json"))
    ap.add_argument("--title", default="Style board")
    ap.add_argument("--embed", action="store_true")
    a = ap.parse_args()
    with open(a.styles, encoding="utf-8") as fh:
        styles = json.load(fh)
    out_dir = os.path.dirname(os.path.abspath(a.out))
    e = html.escape
    nav, rows, cards = [], [], []
    for key, st in styles.items():
        pics = sorted(p for p in glob.glob(os.path.join(a.renders, f"{key}-*.{PICTURE_TYPE}")))
        if not pics:
            continue
        pics.sort(key=lambda p: ("flat" in p, "evening" in p, p))
        nav.append(f'<a href="#{e(key)}">{e(st["label"])}</a>')
        rows.append(f"<tr><td><a href='#{e(key)}'>{e(st['label'])}</a></td><td>{e(st['tagline'])}</td><td>{e(st['lighting'])}</td></tr>")
        imgs = "".join(f'<img src="{img_src(p, a.embed, out_dir)}" alt="{e(st["label"])} {e(os.path.basename(p)[len(key) + 1:-4].replace("-", " "))}" loading="lazy">' for p in pics)
        sw = "".join(f'<div><span style="background:#{e(c)}"></span>{e(n)}</div>' for n, c in st["palette"])
        cards.append(
            f'<section id="{e(key)}"><h2>{e(st["label"])}</h2><p class="tag">{e(st["tagline"])}</p>'
            f'<div class="pics">{imgs}</div><div class="sw">{sw}</div>'
            f'<dl><dt>Materials</dt><dd>{e(st["materials"])}</dd><dt>Furniture</dt><dd>{e(st["furniture"])}</dd>'
            f'<dt>Lighting</dt><dd>{e(st["lighting"])}</dd></dl></section>')
    if not cards:
        raise SystemExit(f"No renders found in {a.renders}. Expected PNG files named like japandi-living")
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(a.title)}</title><style>{CSS}</style></head><body><main><h1>{e(a.title)}</h1>'
            f'<p class="lead">Same layout, different styles. Pictures are quick Blender renders, so treat colours as a guide.</p>'
            f'<nav>{"".join(nav)}</nav><table><tr><th>Style</th><th>Feel</th><th>Lighting</th></tr>{"".join(rows)}</table>'
            f'{"".join(cards)}</main></body></html>')
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(page)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
```
