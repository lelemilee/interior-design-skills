# `layout_check.py`

Save the code block below as `layout_check.py` in your tools folder (see Prepare the tools in SKILL.md). Copy it exactly: it is 528 lines long. It reads a plan JSON and lists what would not work in a real home. It needs only Python.

```python
"""Check a plan JSON for things that would not work in a real home.

Call check() with the plan JSON path. It returns a list of findings, the most
serious first. Each has a level, what it is about, a room, a sentence and the
x, y point on the plan. The levels are problem, tight (it fits, with less room than is
comfortable) and not checked (the plan does not say enough). An empty list
means nothing was found. To leave out some furniture layers, pass their names
as a list called hide. Pieces on two different layers are alternatives, so
they are never checked against each other.

The distances are comfort guidelines, not building rules. The kitchen and
walkway ones follow the US National Kitchen and Bath Association's planning
guidelines, the rest common interior design handbooks.
"""
import heapq
import json
import math
from pathlib import Path

FLAT = {"rug", "pillows", "pendant", "ceiling_fan"}  # nothing to bump into
LIGHT = {"plant", "floor_lamp"}  # easy to move by hand
DEFAULT_SIZE = {"chair": (0.45, 0.45), "floor_lamp": (0.4, 0.4), "plant": (0.5, 0.5)}
TURN = {"S": (0, 1), "N": (0, -1), "E": (1, 0), "W": (-1, 0)}  # where the front points
HINGES = ("start", "end")  # the end of the door nearest the start of its wall, or the other
HALLS = ("hall", "corridor", "passage", "landing", "foyer", "entry", "entrance")
WIDE_DOOR = 1.2  # metres, a door wider than this has two leaves

COOKING = 1.07  # metres to stand and cook in front of a counter
WALKWAY = 0.90
NARROW = 0.60  # a walkway below this is a problem, not just tight
WARDROBE = 0.90
BEDSIDE = 0.60
SINGLE = 1.2  # a bed up to this wide needs only one free side
CHAIR = 0.75  # to pull a chair out and sit down
JOINED = 0.15  # a piece this close in front of a counter is built onto it
END = 0.35  # and it is at the end when no more than this is left beyond it
STAND = 0.90  # counter to keep free beside it
WARDROBE_TOP = 2.35
STEP = 0.1  # metres between the points tried on a walk through the home


# ---------------------------------------------------------------- shapes
# A shape is a list of corners in order, with no dents. It may be turned at
# any angle, so slanted walls work the same way as straight ones.

def size(f):
    w, d = f.get("w"), f.get("d")
    return (w, d) if w and d else DEFAULT_SIZE.get(f["type"], (0.6, 0.6))


def front(f):
    """Which way a piece faces on the plan. Anything but S, N, E or W counts as S, as in the renders."""
    return TURN.get(f.get("facing"), TURN["S"])


def to_plan(f, a, b):
    """A point given from the piece's centre (a to its side, b to its front) on the plan."""
    fx, fy = front(f)
    return f["at"][0] + a * fy + b * fx, f["at"][1] - a * fx + b * fy


def from_plan(f, x, y):
    fx, fy = front(f)
    dx, dy = x - f["at"][0], y - f["at"][1]
    return dx * fy - dy * fx, dx * fx + dy * fy


def area_of(f, a0, b0, a1, b1):
    return [to_plan(f, a, b) for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))]


def body(f):
    w, d = size(f)
    return area_of(f, -w / 2, -d / 2, w / 2, d / 2)


def seats(f):
    """The stools and dining chairs that come with a piece."""
    w, d = size(f)
    if f["type"] == "island":
        n = 3 if w >= 1.8 else 2
        return [area_of(f, x - 0.17, d / 2, x + 0.17, d / 2 + 0.32)
                for x in (-w / 2 + w / n * (i + 0.5) for i in range(n))]
    if f["type"] == "dining_table":
        n = max(1, f.get("seats", 4) // 2)
        return [area_of(f, x - 0.225, s * (d / 2 + 0.12) - 0.225, x + 0.225, s * (d / 2 + 0.12) + 0.225)
                for s in (-1, 1) for x in (-w / 2 + w / n * (i + 0.5) for i in range(n))]
    return []


def middle(shape):
    return sum(p[0] for p in shape) / len(shape), sum(p[1] for p in shape) / len(shape)


def edges(shape):
    return zip(shape, shape[1:] + shape[:1])


def depth(one, two):
    """How far two shapes run into each other, in metres. Zero or less when apart."""
    best = math.inf
    for shape in (one, two):
        for (x0, y0), (x1, y1) in edges(shape):
            n = math.hypot(x1 - x0, y1 - y0)
            nx, ny = (y1 - y0) / n, (x0 - x1) / n
            p = [x * nx + y * ny for x, y in one]
            q = [x * nx + y * ny for x, y in two]
            best = min(best, max(p) - min(q), max(q) - min(p))
    return best


def cut(shape, axis, limit, keep_above):
    """The part of a shape above or below a limit on one axis."""
    out = []
    for p, q in edges(shape):
        a, b = p[axis] - limit, q[axis] - limit
        if not keep_above:
            a, b = -a, -b
        if a >= 0:
            out.append(p)
        if (a > 0 > b) or (a < 0 < b):
            k = a / (a - b)
            out.append((p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k))
    return out


def away(shape, x, y):
    """Distance from a point to a shape, zero when the point is inside it."""
    best, side = math.inf, set()
    for (x0, y0), (x1, y1) in edges(shape):
        ux, uy = x1 - x0, y1 - y0
        k = max(0.0, min(1.0, ((x - x0) * ux + (y - y0) * uy) / (ux * ux + uy * uy or 1)))
        best = min(best, math.hypot(x - x0 - ux * k, y - y0 - uy * k))
        side.add(ux * (y - y0) - uy * (x - x0) > 0)
    return 0.0 if len(side) == 1 else best


def inside(polygon, x, y):
    """True when the point is inside a room outline, whatever its shape."""
    hit = False
    for (x0, y0), (x1, y1) in edges(polygon):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


# ---------------------------------------------------------------- the home

def room_number(plan, x, y):
    """Place in the plan's list of the room at a point. Two rooms may share a name, never a number."""
    return next((i for i, r in enumerate(plan["rooms"]) if inside(r["polygon"], x, y)), None)


def room_at(plan, x, y):
    i = room_number(plan, x, y)
    return None if i is None else plan["rooms"][i]["name"]


def is_hall(name):
    words = "".join(c if c.isalnum() else " " for c in name.lower()).split()
    return any(word.startswith(HALLS) for word in words)


def walls_and_openings(plan):
    """Solid wall pieces as shapes, and every window, door and opening with its place."""
    solid, holes = [], []
    for w in plan["walls"]:
        (ax, ay), (bx, by) = w["from"], w["to"]
        long = math.hypot(bx - ax, by - ay)
        if long < 0.001:
            continue  # a wall with no length, left over from tracing
        ux, uy = (bx - ax) / long, (by - ay) / long
        half = w.get("thickness", 0.15) / 2

        def part(s0, s1):
            return [(ax + ux * s - uy * h, ay + uy * s + ux * h)
                    for s, h in ((s0, half), (s1, half), (s1, -half), (s0, -half))]

        done = -half
        for o in sorted(w.get("openings", []), key=lambda o: o["at"]):
            s0, s1 = o["at"], o["at"] + o["width"]
            shape = part(s0, s1)
            mx, my = middle(shape)
            sides = {k: room_at(plan, mx - uy * k * (half + 0.2), my + ux * k * (half + 0.2)) for k in (1, -1)}
            holes.append({"is": o, "shape": shape, "half": half, "off": (-uy, ux), "sides": sides,
                          "ends": ((ax + ux * s0, ay + uy * s0), (ax + ux * s1, ay + uy * s1)),
                          "outer": bool(w.get("structural"))})
            if o["kind"] != "window":
                if s0 > done:
                    solid.append(part(done, s0))
                done = s1
        if long + half > done:
            solid.append(part(done, long + half))
    return solid, holes


def swing(hole, hinge, side, share=1.0):
    """Points the edge and face of a door pass as it opens to a right angle.

    hinge is a place in HINGES. side is 1 or -1, for the two sides of the wall.
    share is the part of the doorway that this leaf fills.
    """
    (px, py), (qx, qy) = hole["ends"][hinge], hole["ends"][1 - hinge]
    wide = math.dist((px, py), (qx, qy))
    ux, uy = (qx - px) / wide, (qy - py) / wide
    nx, ny = hole["off"][0] * side, hole["off"][1] * side
    frame = 0.05
    px, py = px + ux * frame + nx * hole["half"], py + uy * frame + ny * hole["half"]
    reach = wide * share - 2 * frame * share
    for turn in range(5, 91, 5):
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        for k in range(4, 21):
            r = reach * k / 20
            yield px + (ux * c + nx * s) * r, py + (uy * c + ny * s) * r


def ways_to_open(hole, pieces, walls):
    """Every way the plan lets a door open: (room, what it hits). A wide door opens both its leaves."""
    o = hole["is"]
    wide = o["width"] > WIDE_DOOR
    for side, room in hole["sides"].items():
        if room is None or o.get("opens_into", room) != room:
            continue
        for hinge in (0, 1):
            if wide:
                if hinge:
                    continue
                points = [p for leaf in (0, 1) for p in swing(hole, leaf, side, 0.5)]
            elif o.get("hinge") in HINGES and o["hinge"] != HINGES[hinge]:
                continue
            else:
                points = list(swing(hole, hinge, side))
            hits = {called(f) for f, shape in pieces if any(away(shape, x, y) == 0 for x, y in points)}
            # A wall that the hinge side leans on is fine, one in the way of the door is not.
            if any(depth_at(w, x, y) > min(0.06, 0.3 * math.dist(w[1], w[2])) for w in walls for x, y in points):
                hits.add("wall")
            yield room, sorted(hits)


def depth_at(shape, x, y):
    """How deep a point sits inside a shape, zero outside it."""
    if away(shape, x, y) > 0:
        return 0.0
    return min(abs((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)) / math.hypot(x1 - x0, y1 - y0)
               for (x0, y0), (x1, y1) in edges(shape))


def may_slide(hole):
    """True for a wide door, unless the plan says which way it swings."""
    return hole["is"]["width"] > WIDE_DOOR and "opens_into" not in hole["is"]


def called(f):
    return f["type"].replace("_", " ")


def rivals(f, g):
    """True for pieces on two different layers, which are never in the room together."""
    return bool(f.get("layer") and g.get("layer") and f["layer"] != g["layer"])


# ---------------------------------------------------------------- the checks

def check(plan, hide=()):
    if not isinstance(plan, dict):
        plan = json.loads(Path(plan).read_text(encoding="utf-8"))
    if isinstance(hide, str):
        raise TypeError("hide must be a list of layer names, not text")
    found = []

    def say(level, about, room, text, at):
        entry = {"level": level, "about": about, "room": room, "text": text, "at": [round(at[0], 2), round(at[1], 2)]}
        if entry not in found:
            found.append(entry)

    walls, holes = walls_and_openings(plan)
    items = [f for f in plan.get("furniture", []) if f.get("layer") not in hide and f["type"] not in FLAT]
    solid = [(f, body(f)) for f in items]
    full = [(f, shape) for f, b in solid for shape in [b] + seats(f)]

    def home(f):
        return room_at(plan, *f["at"]) or f.get("room") or "home"

    if not items:
        say("not checked", "furniture", "home", "The plan has no furniture yet, so only doors and walking routes were checked.", (0, 0))

    # Pieces inside each other, inside a wall or outside the home.
    for i, (f, a) in enumerate(solid):
        for g, b in solid[i + 1:]:
            tucked = "chair" in (f["type"], g["type"]) and {f["type"], g["type"]} & {"desk", "dining_table", "island"}
            if not tucked and not rivals(f, g) and depth(a, b) > 0.02:
                say("problem", "overlap", home(f), "The " + called(f) + " and the " + called(g) + " are in the same place.", f["at"])
        into = max((depth(a, w) for w in walls), default=0)
        if into > 0.02:
            say("problem", "overlap", home(f), "The " + called(f) + " goes " + str(round(into * 100)) + " cm into a wall.", f["at"])
        elif plan["rooms"] and room_at(plan, *f["at"]) is None:
            say("problem", "overlap", home(f), "The " + called(f) + " is not inside any room outlined in the plan.", f["at"])

    # Doors that cannot open.
    for hole in (h for h in holes if h["is"]["kind"] == "door"):
        ways = list(ways_to_open(hole, full, walls))
        at, wide = middle(hole["shape"]), f"{hole['is']['width']:.2f} m wide"

        def slides(room, hits):
            return ("The door (" + wide + ") is fine if it slides. Leaves that swing into the " + room.lower()
                    + " would hit the " + " and the ".join(hits) + ".")

        if not ways:
            say("not checked", "door", "home", "A door (" + wide + ") does not touch the room it should open into, so its swing was not checked.", at)
            continue
        free = [w for w in ways if not w[1]]
        if not free:
            room, hits = min(ways, key=lambda w: (is_hall(w[0]), len(w[1])))
            if may_slide(hole):
                say("not checked", "door", room, slides(room, hits), at)
                continue
            say("problem", "door", room, "The door (" + wide + ") hits the " + " and the ".join(hits) + " when it opens into the "
                + room.lower() + ".", at)
            continue
        # A tiny store's door may well open out into the hall. A room's should not have to because of its furniture.
        inward = [w for w in ways if not is_hall(w[0]) and w[1] != ["wall"]]
        if "opens_into" not in hole["is"] and inward and all(is_hall(w[0]) for w in free):
            room, hits = min(inward, key=lambda w: len(w[1]))
            if may_slide(hole):
                say("not checked", "door", room, slides(room, hits), at)
                continue
            say("problem", "door", room, "The door (" + wide + ") hits the " + " and the ".join(hits) + " whichever side it is hung on, "
                "so it could only open out into the " + free[0][0].lower() + ".", at)

    # Space to stand in front of a piece or beside it.
    def room_beside(f, a0, a1, start, way, need, skip=(), joins=False):
        """Free metres from a side of the piece. way is 0, 1 for its sides or front, then plus or minus.

        With joins, a piece built onto one end, like a peninsula or a fridge in
        the corner, does not count as long as there is room to stand beside it.
        """
        axis, sign = way
        near = []
        for shape, g in [(s, g) for g, s in full] + [(w, None) for w in walls]:
            if g is not None and (g is f or g["type"] in LIGHT or g["type"] in skip or rivals(f, g)):
                continue
            if g is not None and g["type"] == f["type"] == "counter" and not same_line(f, g):
                continue  # the two arms of a corner kitchen
            local = [from_plan(f, x, y) for x, y in shape]
            if sign < 0:
                local = [(-a, b) if axis == 0 else (a, -b) for a, b in local]
            near.append((local, called(g) if g is not None else "wall"))

        def closest(local, a0, a1):
            """The part of a shape that is in the way between a0 and a1."""
            for limit, along, above in ((a0 + 0.05, 1 - axis, True), (a1 - 0.05, 1 - axis, False),
                                        (start + 0.005, axis, True), (start + need, axis, False)):
                local = cut(local, along, limit, above) if local else []
            return local if len(local) > 2 else []

        for local, name in near * joins:
            part = closest(local, a0, a1)
            along, out = (max(p[k] for p in local) - min(p[k] for p in local) for k in (1 - axis, axis))
            if name == "island" and along > out:
                continue  # it runs along the counter, so it is not a peninsula but too close
            if part and min(p[axis] for p in part) - start < JOINED:
                lo, hi = min(p[1 - axis] for p in part), max(p[1 - axis] for p in part)
                if lo - a0 < END and a1 - hi >= STAND:
                    a0 = hi
                elif a1 - hi < END and lo - a0 >= STAND:
                    a1 = lo
        got, what = need, ""
        for local, name in near:
            part = closest(local, a0, a1)
            if part and min(p[axis] for p in part) - start < got - 0.005:
                got, what = max(0.0, min(p[axis] for p in part) - start), name
        return got, what

    def judge(f, free, need, why, at):
        got, what = free
        if got < need - 0.02:
            start = f"Only {got:.2f} m" if got >= 0.01 else "No space"
            say("problem" if got < need * 0.7 else "tight", "space", home(f),
                start + " between the " + called(f) + " and the " + what + f". Allow {need:.2f} m " + why + ".", at)

    for f in items:
        w, d = size(f)
        kind = f["type"]
        if kind in ("counter", "wardrobe", "desk"):
            need, why, skip = {"counter": (COOKING, "to stand and cook", ()), "wardrobe": (WARDROBE, "to open it", ()),
                               "desk": (CHAIR, "for the chair", ("chair",))}[kind]
            free = room_beside(f, -w / 2, w / 2, d / 2, (1, 1), need, skip, joins=kind == "counter")
            judge(f, free, need, why, to_plan(f, 0, d / 2 + free[0] / 2))
        elif kind == "dining_table":
            for s in (-1, 1):
                free = room_beside(f, -w / 2, w / 2, d / 2, (1, s), CHAIR, ("chair",))
                judge(f, free, CHAIR, "to pull out a chair", to_plan(f, 0, s * (d / 2 + free[0] / 2)))
        elif kind == "bed":
            # Only the part of the bed away from the pillows, so bedside tables do not count.
            sides = [room_beside(f, -d / 2 + 0.6, d / 2, w / 2, (0, s), BEDSIDE, ("side_table",)) for s in (-1, 1)]
            for free in [max(sides, key=lambda v: v[0])] if w <= SINGLE else sides:
                judge(f, free, BEDSIDE, "to get in", f["at"])

    # Windows behind a wardrobe.
    for hole in (h for h in holes if h["is"]["kind"] == "window"):
        for f, b in solid:
            w, d = size(f)
            if f["type"] == "wardrobe" and WARDROBE_TOP > hole["is"].get("sill", 0.9) + 0.2:
                if depth(area_of(f, -w / 2, -d / 2 - 0.12, w / 2, d / 2), hole["shape"]) > 0.05:
                    say("problem", "window", home(f), "The wardrobe stands in front of a window.", middle(hole["shape"]))

    # Walking from the front door to every room, once for each set of alternatives.
    layers = sorted({f["layer"] for f in items if f.get("layer")}) or [None]
    for layer in layers:
        shapes = [s for f, s in full if f.get("layer") in (None, layer) and f["type"] not in LIGHT]
        for level, room, text, at in walk(plan, walls, holes, shapes):
            say(level, "walk", room, text, at)

    order = ("problem", "tight", "not checked")
    return sorted(found, key=lambda r: order.index(r["level"]))


def same_line(f, g):
    """True for two pieces that face the same or opposite ways."""
    return (front(f)[0] == 0) == (front(g)[0] == 0)


def front_doors(holes):
    """Every door that could be the front door: from a room to the outside, in an outer wall if there is one."""
    outside = [h for h in holes if h["is"]["kind"] == "door" and list(h["sides"].values()).count(None) == 1]
    return [h for h in outside if h["outer"]] or outside


def walk(plan, walls, holes, shapes):
    """The widest way from the front door to each room, and where it is narrowest.

    A plan does not say which outer door is the front door. Each is tried and
    the one with the best result counts, because a garden or balcony door may
    well have a sofa across it. When a door into a hall does worse, that is
    pointed out, since it is the likely front door.
    """
    fronts = front_doors(holes)
    if not fronts:
        return [("not checked", "home", "No front door is drawn in an outer wall, so walking routes were not checked.", (0, 0))]
    # Nobody walks out of one outer door and in through another to reach a room.
    walls = walls + [h["shape"] for h in holes if h["outer"] and h["is"]["kind"] != "window"
                     and list(h["sides"].values()).count(None) == 1]
    xs = [x for r in plan["rooms"] for x, _ in r["polygon"]]
    ys = [y for r in plan["rooms"] for _, y in r["polygon"]]
    x0, y0 = min(xs), min(ys)
    across, down = int((max(xs) - x0) / STEP) + 1, int((max(ys) - y0) / STEP) + 1
    gates = [h for h in holes if h["is"]["kind"] != "window"]

    def boxed(shape):
        px, py = [p[0] for p in shape], [p[1] for p in shape]
        return min(px), min(py), max(px), max(py), shape

    def nearest(boxes, x, y):
        best = 5.0
        for ax, ay, bx, by, shape in boxes:
            if math.hypot(max(ax - x, 0, x - bx), max(ay - y, 0, y - by)) < best:
                best = min(best, away(shape, x, y))
        return best

    walls, things = [boxed(w) for w in walls], [boxed(s) for s in shapes]
    gates = [(boxed(h["shape"]), h["is"]["width"]) for h in gates]
    known = {}

    def width(spot):
        """How wide the way is at a point, and the room it is in."""
        if spot not in known:
            x, y = x0 + spot[0] * STEP, y0 + spot[1] * STEP
            wall, thing = nearest(walls, x, y), nearest(things, x, y)
            if wall and thing:
                # A door frame is narrower than a walkway on purpose, so it does not count.
                near = any(away(g[4], x, y) < 0.45 for g, _ in gates)
                wall = max(wall, WALKWAY / 2) if near else wall
            known[spot] = (2 * min(wall, thing) if wall and thing else 0.0, room_number(plan, x, y))
        return known[spot]

    def score(result):
        found, ground = result
        return [sum(f[0] == level for f in found) for level in ("problem", "tight")] + [-ground]

    results = [routes(plan, front, width, x0, y0, across, down) for front in fronts]
    best = min(results, key=score)
    notes = []
    for front, result in zip(fronts, results):
        room = next(name for name in front["sides"].values() if name is not None)
        if is_hall(room) and score(result)[0] > score(best)[0]:
            notes.append(("not checked", room, "From the outer door into the " + room.lower() + " you cannot get to every room that another "
                          "outer door leads to. If it is the front door, clear the way.", middle(front["shape"])))
    return best[0] + notes


def routes(plan, front, width, x0, y0, across, down):
    """What is wrong with the ways in from one front door, and how much ground they reach."""
    fx, fy = middle(front["shape"])
    start = min(((i, j) for i in range(across) for j in range(down)
                 if math.hypot(x0 + i * STEP - fx, y0 + j * STEP - fy) < front["half"] + 0.45
                 and width((i, j))[0] and width((i, j))[1] is not None),
                key=lambda s: math.hypot(x0 + s[0] * STEP - fx, y0 + s[1] * STEP - fy), default=None)
    reached = {}
    queue, done = [(-5.0, start, start)] if start else [], set()
    while queue:
        way, spot, narrow = heapq.heappop(queue)
        if spot in done:
            continue
        done.add(spot)
        wide, room = width(spot)
        # A room counts as reached once there is space to stand in it.
        if room is not None and room not in reached and wide >= NARROW:
            reached[room] = (-way, narrow)
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            to = (spot[0] + di, spot[1] + dj)
            if to in done or not (0 <= to[0] < across and 0 <= to[1] < down):
                continue
            there = width(to)[0]
            if there > 0:
                heapq.heappush(queue, (max(way, -there), to, to if -there > way else narrow))
    out, told = [], set()
    for number, r in enumerate(plan["rooms"]):
        name = r["name"]
        if number not in reached or reached[number][0] < 0.35:
            out.append(("problem", name, "You cannot walk from the front door into the " + name.lower() + ".", middle(r["polygon"])))
            continue
        wide, spot = reached[number]
        if wide < WALKWAY - STEP and spot not in told:
            told.add(spot)
            out.append(("problem" if wide < NARROW - STEP / 2 else "tight", name,
                        "The way from the front door to the " + name.lower() + f" narrows to about {wide:.1f} m. Allow {WALKWAY:.1f} m.",
                        (x0 + spot[0] * STEP, y0 + spot[1] * STEP)))
    return out, len(done)
```
