# `overlay_check.py`

Save the code block below as `overlay_check.py` in your tools folder (see Prepare the tools in SKILL.md). Copy it exactly: it is 108 lines long. It draws the plan on top of the source picture to check alignment, or draws a clean plan picture. It needs Pillow 10.1 or newer.

```python
"""Check a plan JSON against the floor plan picture it came from.

Call draw() with the plan JSON path and a new PNG path. With picture (the
floor plan as PNG or JPEG), scale (picture pixels per metre) and origin (the
pixel x, y where plan point 0, 0 sits), it draws the plan's walls, openings
and room names on top of the picture, so you can see whether walls line up.
Without picture it draws a clean plan alone, at scale pixels per metre.
"""
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FLOOR = {"cement": (214, 209, 200), "wood": (217, 185, 143), "tile": (222, 226, 228), "carpet": (207, 196, 180)}


def font(size):
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


def backed(card, d, items, pad):
    """Write (position, text, colour, font, anchor) items on one pale card.

    The card goes on its own layer under the walls, so the lines stay visible.
    """
    boxes = [d.textbbox(xy, t, font=f, anchor=a) for xy, t, c, f, a in items]
    x0, y0 = min(b[0] for b in boxes) - pad, min(b[1] for b in boxes) - pad
    x1, y1 = max(b[2] for b in boxes) + pad, max(b[3] for b in boxes) + pad
    card.rounded_rectangle([x0, y0, x1, y1], radius=pad, fill=(255, 255, 255, 225))
    for xy, t, c, f, a in items:
        d.text(xy, t, fill=c, font=f, anchor=a)


def draw(plan_path, out_path, picture=None, scale=80.0, origin=(0, 0)):
    if isinstance(origin, str):
        raise TypeError("origin must be two numbers, x and y, not text")
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    s = float(scale)
    xs = [p[0] for w in plan["walls"] for p in (w["from"], w["to"])]
    ys = [p[1] for w in plan["walls"] for p in (w["from"], w["to"])]
    if picture:
        base = Image.open(picture).convert("RGBA")
        ox, oy = float(origin[0]), float(origin[1])
        alpha = 150
    else:
        margin = max(60, int(s * 0.7))  # room for the scale bar below the plan
        base = Image.new("RGBA", (int((max(xs) - min(xs)) * s + 2 * margin), int((max(ys) - min(ys)) * s + 2 * margin)), (250, 249, 246, 255))
        ox, oy = margin - min(xs) * s, margin - min(ys) * s
        alpha = 255
    under = Image.new("RGBA", base.size, (0, 0, 0, 0))
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    card, d = ImageDraw.Draw(under), ImageDraw.Draw(layer)
    P = lambda x, y: (ox + x * s, oy + y * s)
    f_room, f_small = font(max(12, int(s * 0.2))), font(max(10, int(s * 0.14)))

    if not picture:
        for r in plan["rooms"]:
            card.polygon([P(*p) for p in r["polygon"]], fill=FLOOR.get(r.get("floor"), FLOOR["cement"]) + (255,))
        for f in plan.get("furniture", []):
            if f.get("w") and f.get("d") and f["type"] not in ("pillows", "ceiling_fan", "pendant"):
                w, dd = (f["d"], f["w"]) if f.get("facing") in ("E", "W") else (f["w"], f["d"])
                x, y = f["at"]
                d.rectangle([P(x - w / 2, y - dd / 2), P(x + w / 2, y + dd / 2)], outline=(120, 110, 95, 255), width=2)

    for w in plan["walls"]:
        (x0, y0), (x1, y1) = w["from"], w["to"]
        L = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        t = w.get("thickness", 0.15)
        cuts = sorted((o["at"], o["at"] + o["width"], o["kind"]) for o in w.get("openings", []))
        cur = -t / 2
        col = (210, 40, 40, alpha) if picture else (43, 42, 39, 255)
        for a, b, kind in cuts + [(L + t / 2, L + t / 2, None)]:
            if a > cur:
                d.line([P(x0 + ux * cur, y0 + uy * cur), P(x0 + ux * a, y0 + uy * a)], fill=col, width=max(2, int(t * s)))
            if kind:
                oc = (40, 110, 210, alpha) if kind == "window" else (230, 150, 30, alpha)
                d.line([P(x0 + ux * a, y0 + uy * a), P(x0 + ux * b, y0 + uy * b)], fill=oc, width=max(2, int(t * s * 0.4)))
            cur = max(cur, b)

    for r in plan["rooms"]:
        pts = r["polygon"]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2
        pad = max(4, int(s * 0.06))
        x, y = P(cx, cy)
        backed(card, d, [((x, y), r["name"], (30, 30, 30, 255), f_room, "md"),
                         ((x, y + pad), format(area, ".1f") + " sq m", (90, 90, 90, 255), f_small, "ma")], pad)

    # On a picture the scale bar sits on its own card in the lower left corner,
    # inside the picture and clear of the plan's labels.
    half = d.textbbox((0, 0), "1 m", font=f_small, anchor="lm")[3]  # half the text height
    bar = (24, base.size[1] - 24 - half) if picture else P(min(xs), max(ys) + 0.35)
    d.line([bar, (bar[0] + s, bar[1])], fill=(30, 30, 30, 255), width=3)
    at = (bar[0] + s + 8, bar[1])
    if picture:
        right = d.textbbox(at, "1 m", font=f_small, anchor="lm")[2]
        card.rounded_rectangle([bar[0] - 12, bar[1] - 12 - half, right + 12, bar[1] + 12 + half],
                               radius=6, fill=(255, 255, 255, 225))
    d.text(at, "1 m", fill=(30, 30, 30, 255), font=f_small, anchor="lm")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Image.alpha_composite(Image.alpha_composite(base, under), layer).convert("RGB").save(out_path)
    return str(out_path)
```
