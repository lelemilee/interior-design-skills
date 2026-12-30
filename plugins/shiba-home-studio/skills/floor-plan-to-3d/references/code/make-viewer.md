# `make_viewer.py`

Save the code block below as `make_viewer.py` in your tools folder (see Set up the tools in SKILL.md). Copy it exactly: it is 55 lines long. It turns a plan JSON into one HTML file with a three.js 3D model. It needs `viewer-template.html` in the same folder.

```python
"""Turn a plan JSON into a single HTML file with an interactive 3D model.

Give the plan JSON path and, optionally, the HTML file to write.
Open the HTML in a browser. It loads three.js from a CDN, so it needs internet.
"""
import html
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "viewer-template.html")
REQUIRED = ("walls", "rooms")


def check(plan):
    problems = [f"missing '{k}'" for k in REQUIRED if k not in plan]
    for i, w in enumerate(plan.get("walls", [])):
        a, b = w.get("from"), w.get("to")
        if not (a and b):
            problems.append(f"wall {i} needs from and to")
            continue
        length = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        for o in w.get("openings", []):
            if o["at"] < 0 or o["at"] + o["width"] > length + 1e-6:
                problems.append(f"wall {i}: {o['kind']} at {o['at']} m does not fit a {length:.2f} m wall")
    for r in plan.get("rooms", []):
        if len(r.get("polygon", [])) < 3:
            problems.append(f"room {r.get('name')} needs a polygon with 3 or more points")
    return problems


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(src)[0] + "-3d.html"
    with open(src, encoding="utf-8") as fh:
        plan = json.load(fh)
    problems = check(plan)
    if problems:
        for p in problems:
            print("problem:", p, file=sys.stderr)
        raise SystemExit("Plan has problems, listed above.")
    with open(TEMPLATE, encoding="utf-8") as fh:
        page = fh.read()
    data = html.escape(json.dumps(plan), quote=True)
    page = page.replace("__PLAN_ATTR__", data).replace("__TITLE__", html.escape(plan.get("name", "Floor plan")))
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(page)
    print("wrote", out)


if __name__ == "__main__":
    main()
```
