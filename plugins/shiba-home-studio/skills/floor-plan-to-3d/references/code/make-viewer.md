# `make_viewer.py`

Save the code block below as `make_viewer.py` in your tools folder (see Prepare the tools in SKILL.md). Copy it exactly: it is 47 lines long. It turns a plan JSON into one HTML file with a three.js 3D model. It needs `viewer-template.html` in the same folder.

```python
"""Turn a plan JSON into a single HTML file with an interactive 3D model.

Call build() with the plan JSON path and, optionally, the HTML file to write.
Without one, the page goes next to the plan with -3d.html added to its name.
It returns the path of the page. Open the page in a browser. It loads three.js
from a CDN, so it needs internet.
"""
import html
import json
from pathlib import Path

TEMPLATE = Path(__file__).with_name("viewer-template.html")
REQUIRED = ("walls", "rooms")


def check(plan):
    """Return a list of problems with the plan, empty when it looks right."""
    problems = ["missing " + k for k in REQUIRED if k not in plan]
    for i, w in enumerate(plan.get("walls", [])):
        a, b = w.get("from"), w.get("to")
        if not (a and b):
            problems.append("wall " + str(i) + " needs from and to")
            continue
        length = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        for o in w.get("openings", []):
            if o["at"] < 0 or o["at"] + o["width"] > length + 1e-6:
                problems.append("wall " + str(i) + ": " + o["kind"] + " at " + str(o["at"])
                                + " m does not fit a " + format(length, ".2f") + " m wall")
    for r in plan.get("rooms", []):
        if len(r.get("polygon", [])) < 3:
            problems.append("room " + str(r.get("name")) + " needs a polygon with 3 or more points")
    return problems


def build(plan_path, out_path=None):
    src = Path(plan_path)
    out = Path(out_path) if out_path else src.with_name(src.stem + "-3d.html")
    plan = json.loads(src.read_text(encoding="utf-8"))
    problems = check(plan)
    if problems:
        raise ValueError("Plan has problems: " + "; ".join(problems))
    page = TEMPLATE.read_text(encoding="utf-8")
    data = html.escape(json.dumps(plan), quote=True)
    title = html.escape(plan.get("name", "Floor plan"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page.replace("__PLAN_ATTR__", data).replace("__TITLE__", title), encoding="utf-8")
    return str(out)
```
