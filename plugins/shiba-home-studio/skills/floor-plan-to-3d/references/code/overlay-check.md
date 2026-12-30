# `overlay_check.py`

Save the code block below as `overlay_check.py` in your tools folder (see Set up the tools in SKILL.md). Copy it exactly: it is 100 lines long. It draws the plan on top of the source picture to check alignment, or draws a clean plan picture. It needs Pillow 10.1 or newer.

```python
"""Check a plan JSON against the floor plan picture it came from.

Draws the plan's walls, openings and room names on top of the picture, so you
can see at a glance whether walls line up. Without a picture it draws a clean
top-down plan instead.

Usage:
  python overlay_check.py plan.json --out CHECK_PICTURE --image FLOOR_PLAN_PICTURE --scale 52 --origin 40,35
  python overlay_check.py plan.json --out PLAN_PICTURE           (plain drawing, 80 px per metre)
Pictures can be PNG or JPEG files.

--scale is pixels per metre in the picture. --origin is the pixel where plan
point (0, 0) sits. Needs Pillow 10.1 or newer (pip install pillow).
"""
import argparse
import json
import math

from PIL import Image, ImageDraw, ImageFont

FLOOR = {"cement": (214, 209, 200), "wood": (217, 185, 143), "tile": (222, 226, 228), "carpet": (207, 196, 180)}


def font(size):
    try:
        return ImageFont.load_default(size)
    except TypeError:  # Pillow older than 10.1
        pass
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--out", required=True)
    ap.add_argument("--image")
    ap.add_argument("--scale", type=float, default=80.0, help="pixels per metre")
    ap.add_argument("--origin", default=None, help="pixel x,y of plan point 0,0")
    args = ap.parse_args()
    with open(args.plan) as fh:
        plan = json.load(fh)
    s = args.scale
    xs = [p[0] for w in plan["walls"] for p in (w["from"], w["to"])]
    ys = [p[1] for w in plan["walls"] for p in (w["from"], w["to"])]
    if args.image:
        base = Image.open(args.image).convert("RGBA")
        ox, oy = (float(v) for v in (args.origin or "0,0").split(","))
        alpha = 150
    else:
        margin = 60
        base = Image.new("RGBA", (int((max(xs) - min(xs)) * s + 2 * margin), int((max(ys) - min(ys)) * s + 2 * margin)), (250, 249, 246, 255))
        ox, oy = margin - min(xs) * s, margin - min(ys) * s
        alpha = 255
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    P = lambda x, y: (ox + x * s, oy + y * s)
    f_room, f_small = font(max(12, int(s * 0.2))), font(max(10, int(s * 0.14)))

    if not args.image:
        for r in plan["rooms"]:
            d.polygon([P(*p) for p in r["polygon"]], fill=FLOOR.get(r.get("floor"), FLOOR["cement"]) + (255,))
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
        col = (210, 40, 40, alpha) if args.image else (43, 42, 39, 255)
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
        area = abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))) / 2
        d.text(P(cx, cy), r["name"], fill=(30, 30, 30, 255), font=f_room, anchor="md")
        d.text(P(cx, cy + 0.08), f"{area:.1f} sq m", fill=(90, 90, 90, 255), font=f_small, anchor="ma")

    bar = P(min(xs), max(ys) + 0.35)
    d.line([bar, (bar[0] + s, bar[1])], fill=(30, 30, 30, 255), width=3)
    d.text((bar[0] + s + 8, bar[1]), "1 m", fill=(30, 30, 30, 255), font=f_small, anchor="lm")
    Image.alpha_composite(base, layer).convert("RGB").save(args.out)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
```
