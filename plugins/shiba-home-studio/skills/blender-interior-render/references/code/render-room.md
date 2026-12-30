# `render_room.py`

Save the code block below as `render_room.py` in your tools folder (see Prepare the tools in SKILL.md). Copy it exactly: it is 1047 lines long. It builds the scene (walls with windows and doors, floors, furniture, lights, cameras) and renders with Cycles. It reads `styles.json` from the same folder.

```python
"""Render a plan JSON as an interior in Blender, in one of the style presets.

Run inside Blender's Python: call render() with keyword arguments.
Each argument is described in SKILL.md.

Plan coordinates are metres with x to the right and y down the plan.
Blender gets (x, -y, z), so north on the plan (y = 0 side) is +Y in Blender.
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

DEFAULT_STYLES = Path(__file__).with_name("styles.json")
FACING = {"S": 0.0, "E": math.pi / 2, "N": math.pi, "W": -math.pi / 2}
WARM = (1.0, 0.72, 0.45)
WINDOW_W = 30.0      # watts per m2 of window, daytime
FILL_DAY = 1.5      # watts per m2 of ceiling, daytime
FILL_EVENING = 0.8

# ---------------------------------------------------------------- colours

def hx(h):
    """sRGB hex string to linear RGBA."""
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def shade(c, f):
    return (min(c[0] * f, 1), min(c[1] * f, 1), min(c[2] * f, 1), 1.0)


# ---------------------------------------------------------------- materials

_MATS = {}


def _set(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value


def _ramp(nt, src, c1, c2, p1=0.3, p2=0.7):
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = p1
    ramp.color_ramp.elements[0].color = c1
    ramp.color_ramp.elements[1].position = p2
    ramp.color_ramp.elements[1].color = c2
    nt.links.new(src, ramp.inputs["Fac"])
    return ramp.outputs["Color"]


def _coords(nt, scale=(1, 1, 1)):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    return mp.outputs["Vector"]


def _noise(nt, vec, scale, detail=6.0, rough=0.55):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    _set(n, "Roughness", rough)
    nt.links.new(vec, n.inputs["Vector"])
    return n.outputs["Fac"]


def _bump(nt, height, strength, bsdf):
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    nt.links.new(height, b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])


def _brick(nt, c1, c2, mortar, width, row, offset, mortar_size=0.003):
    b = nt.nodes.new("ShaderNodeTexBrick")
    b.offset = offset
    b.inputs["Color1"].default_value = c1
    b.inputs["Color2"].default_value = c2
    b.inputs["Mortar"].default_value = mortar
    b.inputs["Scale"].default_value = 1.0
    b.inputs["Mortar Size"].default_value = mortar_size
    b.inputs["Brick Width"].default_value = width
    b.inputs["Row Height"].default_value = row
    nt.links.new(_coords(nt), b.inputs["Vector"])
    return b


def mat(kind, color, rough=0.5, **k):
    """Procedural material. kind: plain, wood, cement, lime, fabric, leather,
    rock, marble, metal, glow, glass, mirror, plank, tile, rug."""
    key = (kind, tuple(round(x, 4) for x in color), rough, tuple(sorted(k.items())))
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(kind)
    if m.node_tree is None:  # Blender 4 makes material nodes on request
        m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF") or nt.nodes.new("ShaderNodeBsdfPrincipled")
    out = nt.nodes.get("Material Output") or nt.nodes.new("ShaderNodeOutputMaterial")
    if not out.inputs["Surface"].is_linked:
        nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    _set(bsdf, "Base Color", color)
    _set(bsdf, "Roughness", rough)
    base = bsdf.inputs["Base Color"]

    if kind == "wood":
        vec = _coords(nt, (2.0, 2.0, 40.0) if k.get("vertical") else (40.0, 2.0, 2.0))
        nt.links.new(_ramp(nt, _noise(nt, vec, 1.6, 8.0), shade(color, 0.72), shade(color, 1.12)), base)
        _set(bsdf, "Specular IOR Level", 0.35)
    elif kind in ("cement", "lime"):
        f = _noise(nt, _coords(nt), 1.4 if kind == "lime" else 3.0, 8.0, 0.62)
        lo, hi = (0.86, 1.08) if kind == "lime" else (0.9, 1.06)
        nt.links.new(_ramp(nt, f, shade(color, lo), shade(color, hi)), base)
        if kind == "lime":
            _bump(nt, _noise(nt, _coords(nt), 18.0, 6.0), 0.08, bsdf)
    elif kind in ("fabric", "leather"):
        _bump(nt, _noise(nt, _coords(nt), 260.0 if kind == "fabric" else 60.0, 4.0), 0.12, bsdf)
        if kind == "fabric":
            _set(bsdf, "Sheen Weight", 0.4)
        else:
            nt.links.new(_ramp(nt, _noise(nt, _coords(nt), 6.0), shade(color, 0.85), shade(color, 1.08)), base)
            _set(bsdf, "Coat Weight", 0.15)
    elif kind == "rock":
        f = _noise(nt, _coords(nt), 7.0, 10.0, 0.7)
        nt.links.new(_ramp(nt, f, shade(color, 0.75), shade(color, 1.1)), base)
        _bump(nt, f, 0.35, bsdf)
    elif kind == "marble":
        w = nt.nodes.new("ShaderNodeTexWave")
        w.inputs["Scale"].default_value = 2.2
        w.inputs["Distortion"].default_value = 9.0
        w.inputs["Detail"].default_value = 6.0
        nt.links.new(_coords(nt), w.inputs["Vector"])
        nt.links.new(_ramp(nt, w.outputs["Fac"], shade(color, 0.7), color, 0.0, 0.18), base)
        _set(bsdf, "Coat Weight", 0.5)
    elif kind == "metal":
        _set(bsdf, "Metallic", 1.0)
    elif kind == "mirror":
        _set(bsdf, "Metallic", 1.0)
        _set(bsdf, "Roughness", 0.02)
    elif kind == "glow":
        _set(bsdf, "Emission Color", color)
        _set(bsdf, "Emission Strength", k.get("strength", 4.0))
    elif kind == "glass":
        nt.nodes.remove(bsdf)
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        gl = nt.nodes.new("ShaderNodeBsdfGlossy")
        gl.inputs["Roughness"].default_value = 0.02
        fr = nt.nodes.new("ShaderNodeFresnel")
        fr.inputs["IOR"].default_value = 1.45
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(fr.outputs[0], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(gl.outputs[0], mix.inputs[2])
        # Shadow rays pass straight through, so the sun lands on the floor.
        lp = nt.nodes.new("ShaderNodeLightPath")
        clear = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Shadow Ray"], clear.inputs[0])
        nt.links.new(mix.outputs[0], clear.inputs[1])
        nt.links.new(nt.nodes.new("ShaderNodeBsdfTransparent").outputs[0], clear.inputs[2])
        nt.links.new(clear.outputs[0], out.inputs["Surface"])
    elif kind == "plank":
        b = _brick(nt, shade(color, 0.92), shade(color, 1.06), shade(color, 0.6), 2.0, 0.19, 0.5)
        f = _noise(nt, _coords(nt, (30.0, 2.0, 2.0)), 1.5, 8.0)
        grain = _ramp(nt, f, (0.82, 0.82, 0.82, 1), (1.05, 1.05, 1.05, 1))
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs["Factor"].default_value = 1.0
        a = [s for s in mx.inputs if s.type == "RGBA"]
        nt.links.new(b.outputs["Color"], a[0])
        nt.links.new(grain, a[1])
        res = [s for s in mx.outputs if s.type == "RGBA"][0]
        nt.links.new(res, base)
    elif kind == "tile":
        b = _brick(nt, color, shade(color, 0.97), shade(color, 0.78), 0.6, 0.6, 0.0)
        nt.links.new(b.outputs["Color"], base)
        _set(bsdf, "Coat Weight", 0.3)
    elif kind == "rug":
        pattern = k.get("pattern", "plain")
        c2 = k.get("c2", shade(color, 0.8))
        if pattern == "check":
            t = nt.nodes.new("ShaderNodeTexChecker")
            t.inputs["Scale"].default_value = 6.0
            t.inputs["Color1"].default_value = color
            t.inputs["Color2"].default_value = c2
            nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Generated"], t.inputs["Vector"])  # 0 to 1 across the rug
            nt.links.new(t.outputs["Color"], base)
        elif pattern in ("lines", "geo"):
            w = nt.nodes.new("ShaderNodeTexWave")
            w.inputs["Scale"].default_value = 3.0 if pattern == "lines" else 2.0
            if pattern == "geo":
                w.wave_type = "RINGS"
            nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Generated"], w.inputs["Vector"])
            nt.links.new(_ramp(nt, w.outputs["Fac"], c2, color, 0.45, 0.55), base)
        else:
            f = _noise(nt, _coords(nt), 4.0 if pattern == "rough" else 1.5, 6.0)
            nt.links.new(_ramp(nt, f, shade(color, 0.85), shade(color, 1.07)), base)
        _bump(nt, _noise(nt, _coords(nt), 400.0, 2.0), 0.25, bsdf)
    _MATS[key] = m
    return m


# ---------------------------------------------------------------- geometry

COLL = None


def _link(name, bm, material, loc, rot, parent, bevel, smooth):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if material:
        me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    COLL.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    if parent:
        ob.parent = parent
    if bevel:
        mod = ob.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 4 if bevel >= 0.03 else 2
        mod.limit_method = "ANGLE"
        smooth = True
    if smooth and not bevel:
        for p in me.polygons:
            p.use_smooth = True
    elif bevel:
        mod.harden_normals = True
        for p in me.polygons:
            p.use_smooth = True
    return ob


def box(name, size, loc, material, parent=None, rot=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    return _link(name, bm, material, loc, rot, parent, bevel, False)


def cyl(name, r, h, loc, material, parent=None, rot=(0, 0, 0), r2=None, seg=40, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    for f in bm.faces:
        f.smooth = abs(f.normal.z) < 0.9  # smooth sides, flat caps
    return _link(name, bm, material, loc, rot, parent, bevel, False)


def ball(name, r, loc, material, parent=None, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    return _link(name, bm, material, loc, (0, 0, 0), parent, 0.0, True)


def rod(name, a, b, r, material, parent=None):
    a, b = Vector(a), Vector(b)
    d = b - a
    ob = cyl(name, r, d.length, (a + b) / 2, material, parent, seg=16)
    ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return ob


def poly_floor(name, pts, z, material):
    bm = bmesh.new()
    vs = [bm.verts.new((x, -y, z)) for x, y in pts]
    face = bm.faces.new(vs)
    if face.normal.z < 0:
        face.normal_flip()
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return _link(name, bm, material, (0, 0, 0), (0, 0, 0), None, 0.0, False)


def empty(name, loc, rot_z):
    ob = bpy.data.objects.new(name, None)
    COLL.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (0, 0, rot_z)
    return ob


def point_light(name, loc, energy, color=WARM, radius=0.05, parent=None):
    li = bpy.data.lights.new(name, "POINT")
    li.energy = energy
    li.color = color[:3]
    li.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, li)
    COLL.objects.link(ob)
    ob.location = loc
    if parent:
        ob.parent = parent
    return ob


def area_light(name, loc, rot, sx, sy, energy, color=(1, 1, 1)):
    li = bpy.data.lights.new(name, "AREA")
    li.shape = "RECTANGLE"
    li.size, li.size_y = sx, sy
    li.energy = energy
    li.color = color[:3]
    ob = bpy.data.objects.new(name, li)
    COLL.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    return ob


# ---------------------------------------------------------------- style

class Style:
    def __init__(self, preset):
        self.label = preset.get("label", "")
        self.c = {k: hx(v) for k, v in preset["colors"].items()}
        self.s = preset.get("shapes", {})
        s = self.s
        self.fabric = mat("leather" if s.get("leather") else "fabric", self.c["fabric"], 0.75)
        self.cushion = mat("fabric", self.c["fabric"], 0.8)
        self.wood = mat("wood", self.c["wood"], 0.45)
        self.wood_v = mat("wood", self.c["wood"], 0.45, vertical=True)
        self.metal = mat("metal", self.c["metal"], 0.25 if s.get("shiny_metal") else 0.45)
        self.wall = mat("lime" if s.get("limewash") else "plain",
                        self.c["wall"], 0.9)
        self.feature = mat("lime" if s.get("limewash") else "plain", self.c["feature"], 0.85)
        self.ceiling = mat("plain", self.c.get("ceiling", hx("f4f2ec")), 0.9)
        self.white = mat("plain", hx("f3f1ec"), 0.6)
        self.linen = mat("fabric", self.c["accent2"], 0.85)
        self.a1 = mat("fabric", self.c["accent1"], 0.8)
        self.a2 = mat("fabric", self.c["accent2"], 0.8)
        self.stone = mat("rock", self.c["feature"] if s.get("table") == "rock" else hx("d8d2c8"), 0.6)
        self.marble = mat("marble", hx("efe9e2"), 0.25)
        self.dark = mat("plain", hx("141414"), 0.4)
        self.pad = mat("fabric", self.c["pad"], 0.85)
        self.blade = mat("wood", self.c["blade"], 0.5)


# ---------------------------------------------------------------- furniture
# Each builder works in local space: origin on the floor at the item centre,
# w along X, d along Y, front facing -Y.

def sofa(p, st, w, d, ev):
    v = st.s.get("sofa", "block")
    arm, back, seat_h = 0.2, 0.22, 0.42
    bev = 0.07 if v == "plump" else 0.02
    lift = 0.16 if v in ("legs", "frame") else 0.0
    body = st.fabric
    if v == "frame":
        box("frame", (w, d, 0.08), (0, 0, lift + 0.04), st.wood, p)
        for sx in (-1, 1):
            box("arm", (0.06, d - 0.1, 0.5), (sx * (w / 2 - 0.03), 0.05, lift + 0.33), st.wood, p)
        arm = 0.08
    else:
        # Pieces are inset a little so no two faces sit on the same plane (Cycles shows those as black).
        box("base", (w - 2 * arm, d - 0.06, seat_h - 0.14 - lift), (0, 0, lift + (seat_h - 0.14 - lift) / 2), body, p, bevel=bev)
        for sx in (-1, 1):
            box("arm", (arm, d, 0.62 - lift), (sx * (w / 2 - arm / 2), 0, lift + (0.62 - lift) / 2), body, p, bevel=bev)
    if lift:
        for sx in (-1, 1):
            for sy in (-1, 1):
                cyl("leg", 0.025, lift, (sx * (w / 2 - 0.08), sy * (d / 2 - 0.08), lift / 2), st.wood, p, r2=0.018)
    inner = w - 2 * arm
    n = 3 if inner > 1.9 else 2
    cw = inner / n
    for i in range(n):
        x = -inner / 2 + cw * (i + 0.5)
        box("seat", (cw - 0.02, d - back - 0.02, 0.16), (x, -back / 2, seat_h - 0.06), st.cushion, p, bevel=0.05)
        box("back", (cw - 0.02, back, 0.42), (x, d / 2 - back / 2 - 0.02, seat_h + 0.2), st.cushion, p,
            rot=(math.radians(-8), 0, 0), bevel=0.06)
    if v != "frame":
        box("backrest", (w - 2 * arm - 0.01, 0.12, 0.62 - lift), (0, d / 2 - 0.065, lift + (0.62 - lift) / 2), body, p, bevel=bev)


def pillows(p, st, w, d, ev):
    mats = [st.a1, st.a2, st.linen]
    xs = [-w / 2 + 0.45, w / 2 - 0.45, -w / 2 + 0.85]
    for i, x in enumerate(xs[: 3 if w > 2 else 2]):
        box("pillow", (0.44, 0.14, 0.42), (x, d / 2 - 0.36, 0.68), mats[i], p,
            rot=(math.radians(-15), 0, math.radians(8 * (1 if i % 2 else -1))), bevel=0.06)


def table(p, st, w, d, ev, h=0.4):
    v = st.s.get("table", "wood")
    r = min(w, d) / 2
    if v == "rock":
        box("top", (w, d, 0.09), (0, 0, h - 0.045), st.stone, p, bevel=0.03)
        box("base", (w * 0.6, d * 0.6, h - 0.09), (0, 0, (h - 0.09) / 2), st.stone, p, bevel=0.03)
    elif v == "tulip":
        cyl("top", r, 0.03, (0, 0, h - 0.015), st.white, p)
        cyl("stem", 0.05, h, (0, 0, h / 2), st.metal, p, r2=0.035)
        cyl("foot", r * 0.55, 0.03, (0, 0, 0.015), st.metal, p, r2=r * 0.5)
    elif v == "drum":
        cyl("drum", r, h, (0, 0, h / 2), st.wood_v, p, bevel=0.01)
    elif v == "marble":
        cyl("top", r, 0.04, (0, 0, h - 0.02), st.marble, p)
        cyl("base", r * 0.55, h - 0.04, (0, 0, (h - 0.04) / 2), st.metal, p)
    else:
        cyl("top", r, 0.04, (0, 0, h - 0.02), st.wood, p, bevel=0.005)
        for a in range(4):
            ang = math.pi / 4 + a * math.pi / 2
            cyl("leg", 0.025, h - 0.04, (math.cos(ang) * r * 0.6, math.sin(ang) * r * 0.6, (h - 0.04) / 2), st.wood, p)
    box("book", (0.24, 0.18, 0.04), (r * 0.2, -r * 0.15, h + 0.02), st.a1, p, rot=(0, 0, 0.3))
    cyl("bowl", 0.09, 0.07, (-r * 0.3, r * 0.2, h + 0.035), st.a2, p, r2=0.11)


def side_table(p, st, w, d, ev):
    r = min(w, d) / 2
    cyl("top", r, 0.03, (0, 0, 0.5), st.wood, p)
    cyl("stem", 0.03, 0.5, (0, 0, 0.25), st.metal, p)
    cyl("foot", r * 0.6, 0.02, (0, 0, 0.01), st.metal, p)


def lamp(p, st, w, d, ev):
    v = st.s.get("lamp", "paper")
    shade_m = mat("glow", st.c["pad"], strength=6.0) if ev else st.linen
    if v == "arc":
        box("base", (0.3, 0.3, 0.06), (0, 0, 0.03), st.marble, p)
        pts = [(0, 0.0, 0.06)]
        for i in range(1, 9):
            t = i / 8
            pts.append((0, -1.25 * (1 - math.cos(t * math.pi / 2)), 0.06 + 1.85 * math.sin(t * math.pi / 2)))
        for a, b in zip(pts, pts[1:]):
            rod("arc", a, b, 0.012, st.metal, p)
        tip = pts[-1]
        cyl("dome", 0.2, 0.18, (0, tip[1], tip[2] - 0.12), st.metal, p, r2=0.06)
        light_at = (0, tip[1], tip[2] - 0.25)
    elif v == "tripod":
        for a in range(3):
            ang = a * 2 * math.pi / 3
            rod("leg", (math.cos(ang) * 0.3, math.sin(ang) * 0.3, 0), (0, 0, 1.25), 0.014, st.wood, p)
        cyl("shade", 0.24, 0.32, (0, 0, 1.38), shade_m, p, r2=0.2)
        light_at = (0, 0, 1.3)
    elif v == "mushroom":
        cyl("stem", 0.04, 0.5, (0, 0, 0.25), st.metal, p, r2=0.03)
        ball("dome", 0.26, (0, 0, 0.5), shade_m, p, scale=(1, 1, 0.55))
        light_at = (0, 0, 0.45)
    elif v == "globe":
        cyl("foot", 0.14, 0.03, (0, 0, 0.015), st.metal, p)
        cyl("pole", 0.012, 1.4, (0, 0, 0.7), st.metal, p)
        ball("globe", 0.17, (0, 0, 1.5), mat("glow", hx("fff4e3"), strength=5.0) if ev else st.white, p)
        light_at = (0, 0, 1.5)
    else:
        cyl("foot", 0.12, 0.03, (0, 0, 0.015), st.metal, p)
        cyl("pole", 0.012, 1.2, (0, 0, 0.6), st.metal, p)
        cyl("shade", 0.22, 0.5, (0, 0, 1.35), shade_m, p)
        light_at = (0, 0, 1.3)
    if ev:
        point_light("lamp", light_at, 45, parent=p, radius=0.1)


def fan(p, st, H, ev):
    cyl("rod", 0.015, 0.3, (0, 0, H - 0.15), st.metal, p)
    cyl("hub", 0.11, 0.1, (0, 0, H - 0.33), st.metal, p)
    for i in range(3):
        a = i * 2 * math.pi / 3
        box("blade", (0.62, 0.13, 0.012), (math.cos(a) * 0.42, math.sin(a) * 0.42, H - 0.33), st.blade, p,
            rot=(0.08, 0, a), bevel=0.004)
    cyl("light", 0.1, 0.06, (0, 0, H - 0.41), mat("glow", hx("fff1dc"), strength=8.0) if ev else st.white, p)
    if ev:
        point_light("fan", (0, 0, H - 0.5), 30, parent=p, radius=0.08)


def pendant(p, st, H, ev):
    cyl("cord", 0.004, H - 1.7, (0, 0, (H + 1.7) / 2), st.dark, p)
    shade_m = mat("glow", st.c["pad"], strength=5.0) if ev else st.metal
    cyl("shade", 0.25, 0.22, (0, 0, 1.6), shade_m if st.s.get("lamp") in ("paper", "globe") else st.metal, p, r2=0.05)
    if ev:
        point_light("pendant", (0, 0, 1.5), 60, parent=p, radius=0.06)


def tv_console(p, st, w, d, ev, H=2.6):
    s = st.s
    box("console", (w, d, 0.42), (0, 0, 0.27), st.wood, p, bevel=0.006)
    for sx in (-1, 1):
        box("leg", (0.04, d - 0.06, 0.06), (sx * (w / 2 - 0.1), 0, 0.03), st.metal, p)
    pw, back = w + 1.0, d / 2 + 0.015
    if s.get("slats"):
        box("panel", (pw, 0.02, H), (0, back + 0.01, H / 2), st.dark, p)
        n = int(pw / 0.09)
        for i in range(n):
            box("slat", (0.045, 0.03, H - 0.02), (-pw / 2 + 0.045 + i * pw / n, back - 0.01, H / 2), st.wood_v, p)
    elif s.get("flutes"):
        box("panel", (pw, 0.02, H), (0, back + 0.01, H / 2), st.feature, p)
        n = int(pw / 0.06)
        for i in range(n):
            cyl("flute", 0.025, H - 0.02, (-pw / 2 + 0.03 + i * pw / n, back - 0.005, H / 2), st.feature, p, seg=12)
    elif s.get("feature_wall") or s.get("limewash") or s.get("two_tone"):
        h = 1.2 if s.get("two_tone") else H
        box("panel", (pw + 1.0, 0.02, h), (0, back, h / 2), st.feature, p)
    box("tv", (1.4, 0.04, 0.8), (0, back - 0.04, 1.25), st.dark, p, bevel=0.005)
    if s.get("light_frames"):
        for sx in (-1, 1):
            box("frame", (0.5, 0.03, 0.65), (sx * (w / 2 + 0.25), back - 0.03, 1.55), st.white, p)
            box("art", (0.4, 0.035, 0.55), (sx * (w / 2 + 0.25), back - 0.035, 1.55), st.a1 if sx < 0 else st.a2, p)
    cyl("vase", 0.07, 0.28, (w / 2 - 0.2, 0, 0.62), st.a2, p, r2=0.04)


def plant(p, st, w, d, ev):
    cyl("pot", 0.18, 0.35, (0, 0, 0.175), st.stone, p, r2=0.22)
    leaf = mat("fabric", hx("4f6b3c"), 0.6)
    for i in range(9):
        a = i * 2.4
        h = 0.6 + (i % 4) * 0.22
        ball("leaf", 0.16, (math.cos(a) * 0.12, math.sin(a) * 0.12, h), leaf, p, scale=(1, 0.35, 1.6))


def counter(p, st, w, d, ev, H=2.6):
    body = st.white if st.s.get("sofa") != "frame" else st.wood
    box("base", (w, d, 0.86), (0, 0, 0.43), body, p)
    box("top", (w + 0.02, d + 0.02, 0.04), (0, 0, 0.88), st.stone, p)
    box("splash", (w, 0.02, 0.55), (0, d / 2 - 0.01, 1.175), mat("tile", st.c["accent2"], 0.3), p)
    box("upper", (w, 0.35, 0.7), (0, d / 2 - 0.175, 1.85), body, p)
    box("sink", (0.6, 0.4, 0.02), (-w / 4, -0.02, 0.905), st.metal, p)
    box("hob", (0.6, 0.5, 0.01), (w / 4, -0.02, 0.905), st.dark, p)
    for i in range(int(w / 0.6)):
        box("gap", (0.004, 0.005, 0.8), (-w / 2 + 0.6 * (i + 1), -d / 2 - 0.002, 0.43), st.dark, p)


def island(p, st, w, d, ev):
    box("base", (w - 0.1, d - 0.25, 0.86), (0, 0.12, 0.43), st.wood, p)
    box("top", (w, d, 0.04), (0, 0, 0.9), st.stone, p)
    n = 3 if w >= 1.8 else 2
    for i in range(n):
        x = -w / 2 + w / n * (i + 0.5)
        cyl("stool", 0.17, 0.05, (x, -d / 2 - 0.15, 0.65), st.cushion, p, bevel=0.01)
        cyl("pole", 0.02, 0.63, (x, -d / 2 - 0.15, 0.315), st.metal, p)
        cyl("ring", 0.18, 0.02, (x, -d / 2 - 0.15, 0.01), st.metal, p)


def chair(p, st, w, d, ev):
    seat = st.cushion
    box("seat", (0.45, 0.45, 0.05), (0, 0, 0.46), seat, p, bevel=0.015)
    box("back", (0.43, 0.04, 0.42), (0, 0.21, 0.72), st.wood, p, rot=(math.radians(-6), 0, 0), bevel=0.01)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl("leg", 0.02, 0.44, (sx * 0.19, sy * 0.19, 0.22), st.wood, p, r2=0.015)


def dining_table(p, st, w, d, ev, seats=4):
    box("top", (w, d, 0.04), (0, 0, 0.73), st.wood, p, bevel=0.006)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box("leg", (0.05, 0.05, 0.71), (sx * (w / 2 - 0.08), sy * (d / 2 - 0.08), 0.355), st.wood, p)
    per = max(1, seats // 2)
    for side in (-1, 1):
        for i in range(per):
            x = -w / 2 + w / per * (i + 0.5)
            c = empty("chair", (x, side * (d / 2 + 0.12), 0), 0 if side > 0 else math.pi)
            c.parent = p
            chair(c, st, 0.45, 0.45, ev)
    cyl("vase", 0.06, 0.22, (0.1, 0, 0.86), st.a2, p, r2=0.035)


def bed(p, st, w, d, ev):
    box("frame", (w + 0.06, d + 0.04, 0.28), (0, 0, 0.16), st.wood, p, bevel=0.01)
    box("mattress", (w - 0.04, d - 0.08, 0.22), (0, -0.02, 0.4), st.white, p, bevel=0.04)
    box("cover", (w + 0.02, d * 0.62, 0.06), (0, -d / 2 + d * 0.31, 0.53), st.linen, p, bevel=0.03)
    box("throw", (w + 0.04, 0.35, 0.07), (0, -d / 2 + 0.3, 0.55), st.a1, p, bevel=0.03)
    for sx in (-1, 1):
        box("pillow", (w / 2 - 0.12, 0.38, 0.14), (sx * w / 4, d / 2 - 0.3, 0.58), st.white, p,
            rot=(math.radians(-12), 0, 0), bevel=0.06)
    box("head", (w + 0.1, 0.08, 0.75), (0, d / 2 + 0.03, 0.62), st.fabric, p, bevel=0.03)
    box("artframe", (w * 0.55, 0.025, 0.5), (0, d / 2 - 0.02, 1.5), st.wood, p)
    box("art", (w * 0.55 - 0.08, 0.03, 0.42), (0, d / 2 - 0.025, 1.5), st.a2, p)


def wardrobe(p, st, w, d, ev, H=2.6):
    h = H - 0.25
    box("body", (w, d, h), (0, 0, h / 2), st.wood if st.s.get("sofa") in ("frame",) else st.white, p)
    n = max(2, round(w / 0.6))
    for i in range(1, n):
        box("gap", (0.006, 0.006, h - 0.04), (-w / 2 + w / n * i, -d / 2 - 0.002, h / 2), st.dark, p)
    for i in range(n):
        x = -w / 2 + w / n * (i + 0.5) + (0.2 if i % 2 == 0 else -0.2) * w / n
        box("pull", (0.02, 0.02, 0.3), (x, -d / 2 - 0.012, 1.1), st.metal, p)


def vanity(p, st, w, d, ev):
    box("cabinet", (w, d, 0.5), (0, 0, 0.55), st.wood, p)
    box("top", (w, d, 0.03), (0, 0, 0.815), st.stone, p)
    cyl("basin", 0.2, 0.12, (0, -0.03, 0.89), st.white, p, r2=0.16)
    box("mirror", (min(0.8, w - 0.1), 0.02, 0.9), (0, d / 2 - 0.01, 1.5), mat("mirror", hx("dddddd")), p)


def desk(p, st, w, d, ev):
    box("top", (w, d, 0.03), (0, 0, 0.735), st.wood, p)
    for sx in (-1, 1):
        box("side", (0.03, d - 0.04, 0.72), (sx * (w / 2 - 0.03), 0, 0.36), st.metal, p)
    box("screen", (0.6, 0.03, 0.36), (0, d / 2 - 0.15, 1.02), st.dark, p)
    box("stand", (0.06, 0.06, 0.12), (0, d / 2 - 0.15, 0.81), st.metal, p)


def daybed(p, st, w, d, ev):
    box("frame", (w, d, 0.3), (0, 0, 0.15), st.wood, p, bevel=0.01)
    box("mattress", (w - 0.06, d - 0.06, 0.16), (0, 0, 0.38), st.cushion, p, bevel=0.04)
    for sy in (-1, 1):
        box("pillow", (w - 0.2, 0.3, 0.14), (0, sy * (d / 2 - 0.3), 0.52), st.a2, p, bevel=0.05)


def rug(p, st, w, d, ev):
    pattern = st.s.get("rug", "plain")
    m = mat("rug", st.c["rug"], 0.95, pattern=pattern, c2=st.c.get("accent2"))
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    bmesh.ops.scale(bm, vec=Vector((w, d, 1)), verts=bm.verts)
    ob = _link("rug", bm, m, (0, 0, 0.012), (0, 0, 0), p, 0.0, False)
    sol = ob.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.012
    sol.offset = -1.0


def generic(p, st, w, d, ev, h=0.8):
    box("item", (w, d, h), (0, 0, h / 2), st.wood, p, bevel=0.01)


BUILDERS = {
    "sofa": sofa, "pillows": pillows, "coffee_table": table, "side_table": side_table,
    "floor_lamp": lamp, "tv_console": tv_console, "plant": plant, "counter": counter,
    "island": island, "chair": chair, "dining_table": dining_table, "bed": bed,
    "wardrobe": wardrobe, "vanity": vanity, "desk": desk, "daybed": daybed, "rug": rug,
}
DEFAULT_SIZE = {"chair": (0.45, 0.45), "floor_lamp": (0.4, 0.4), "plant": (0.5, 0.5)}


# ---------------------------------------------------------------- building

def build_walls(plan, st, ev):
    H = plan.get("ceiling", 2.6)
    xs = [p[0] for w in plan["walls"] for p in (w["from"], w["to"])]
    ys = [p[1] for w in plan["walls"] for p in (w["from"], w["to"])]
    centre = Vector(((min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2))
    frame = mat("metal", st.c["metal"], 0.4) if st.label != "Scandinavian" else mat("plain", hx("f4f4f2"), 0.4)
    glass = mat("glass", (1, 1, 1, 1))
    windows = []
    for i, w in enumerate(plan["walls"]):
        a = Vector((w["from"][0], -w["from"][1]))
        b = Vector((w["to"][0], -w["to"][1]))
        L = (b - a).length
        u = (b - a).normalized()
        n = Vector((-u.y, u.x))
        t = w.get("thickness", 0.15)
        ang = math.atan2(u.y, u.x)
        mid_line = (a + b) / 2
        inward = n if (centre - mid_line).dot(n) > 0 else -n
        ext = t / 2

        top = H + i * 0.0007  # tiny height steps so wall tops never share a plane

        def piece(s0, s1, z0, z1, material=None):
            if s1 - s0 < 1e-3 or z1 - z0 < 1e-3:
                return
            z1 = top if z1 >= H else z1
            c = a + u * ((s0 + s1) / 2)
            box("wall" + str(i), (s1 - s0, t, z1 - z0), (c.x, c.y, (z0 + z1) / 2), material or st.wall, rot=(0, 0, ang))

        ops = sorted(w.get("openings", []), key=lambda o: o["at"])
        # Start a hair short and end a hair long, so corner faces never sit on the same plane.
        cur = -ext + 0.002
        for o in ops:
            s0, s1 = o["at"], o["at"] + o["width"]
            piece(cur, s0, 0, H)
            head = o.get("head", 2.1)
            piece(s0, s1, head, H)
            if o["kind"] == "window":
                sill = o.get("sill", 0.9)
                piece(s0, s1, 0, sill)
                c = a + u * ((s0 + s1) / 2)
                box("glass", (s1 - s0, 0.01, head - sill), (c.x, c.y, (sill + head) / 2), glass, rot=(0, 0, ang))
                for z in (sill + 0.02, head - 0.02):
                    box("wframe", (s1 - s0, t * 0.5, 0.04), (c.x, c.y, z), frame, rot=(0, 0, ang))
                for s in (s0 + 0.02, s1 - 0.02) + (((s0 + s1) / 2,) if s1 - s0 > 1.2 else ()):
                    p = a + u * s
                    box("wframe", (0.04, t * 0.5, head - sill), (p.x, p.y, (sill + head) / 2), frame, rot=(0, 0, ang))
                if w.get("structural"):
                    windows.append((c, inward, ang, s1 - s0, head - sill, (sill + head) / 2, t))
            elif o["kind"] == "door" and w.get("structural"):
                c = a + u * ((s0 + s1) / 2)
                box("door", (s1 - s0 - 0.02, 0.045, head - 0.01), (c.x, c.y, head / 2), st.wood_v, rot=(0, 0, ang))
            cur = s1
        piece(cur, L + ext + 0.002, 0, H)
    return windows, H


def build_rooms(plan, st, H, ceiling=True):
    floor_mats = {
        "cement": mat("cement", st.c["floor"], 0.55),
        "wood": mat("plank", st.c["wood"], 0.45),
        "tile": mat("tile", hx("dcd9d2"), 0.35),
        "carpet": mat("fabric", st.c["rug"], 0.95),
    }
    for r in plan["rooms"]:
        poly_floor("floor_" + r["name"], r["polygon"], 0.0, floor_mats.get(r.get("floor", "cement"), floor_mats["cement"]))
    xs = [x for r in plan["rooms"] for x, _ in r["polygon"]]
    ys = [y for r in plan["rooms"] for _, y in r["polygon"]]
    pad = 0.3
    ceiling_pts = [(min(xs) - pad, min(ys) - pad), (max(xs) + pad, min(ys) - pad),
                   (max(xs) + pad, max(ys) + pad), (min(xs) - pad, max(ys) + pad)]
    if ceiling:
        c = poly_floor("ceiling", ceiling_pts, H, st.ceiling)
        for f in c.data.polygons:
            f.flip()


def build_furniture(plan, st, H, ev, hidden):
    for i, f in enumerate(plan.get("furniture", [])):
        if f.get("layer") in hidden:
            continue
        t = f["type"]
        x, y = f["at"]
        w, d = f.get("w"), f.get("d")
        if w is None or d is None:
            w, d = DEFAULT_SIZE.get(t, (0.6, 0.6))
        p = empty(t + str(i), (x, -y, 0), FACING.get(f.get("facing", "S"), 0.0))
        if t == "ceiling_fan":
            fan(p, st, H, ev)
        elif t == "pendant":
            pendant(p, st, H, ev)
        elif t in ("tv_console", "counter", "wardrobe"):
            build = BUILDERS[t]
            build(p, st, w, d, ev, H=H)
        elif t == "dining_table":
            dining_table(p, st, w, d, ev, seats=f.get("seats", 4))
        else:
            BUILDERS.get(t, generic)(p, st, w, d, ev)


def sun_turn(ix, iy, offset=28.0):
    """Turn of the sun about the vertical so it shines in through a window.

    ix, iy is the window's inward direction in scene axes. The sun keeps a
    small sideways offset so its patches fall at an angle.
    """
    return math.atan2(ix, -iy) + math.radians(offset)


def sun_window(windows):
    """The biggest window, which the sun shines through, or None without windows."""
    return max(windows, key=lambda w: w[3] * w[4], default=None)


def build_lights(plan, st, windows, H, ev):
    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = hx("0b1020") if ev else hx("dfe8f2")
    bg.inputs["Strength"].default_value = 0.4 if ev else 1.0
    if not ev:
        sun = bpy.data.lights.new("sun", "SUN")
        sun.energy = 3.5
        sun.angle = math.radians(2)
        sun.color = (1.0, 0.95, 0.88)
        so = bpy.data.objects.new("sun", sun)
        COLL.objects.link(so)
        big = sun_window(windows)
        turn = sun_turn(big[1].x, big[1].y) if big else math.radians(28)
        so.rotation_euler = (math.radians(-48), 0, turn)
    for k, (c, inward, ang, ww, wh, zc, t) in enumerate(windows):
        if ev:
            continue
        loc = c + inward * (t / 2 + 0.03)
        rot_z = math.atan2(-inward.x, inward.y)
        area_light("window" + str(k), (loc.x, loc.y, zc), (math.pi / 2, 0, rot_z), ww, wh, WINDOW_W * ww * wh, (0.95, 0.97, 1.0))
    for r in plan["rooms"]:
        xs = [x for x, _ in r["polygon"]]
        ys = [y for _, y in r["polygon"]]
        sx, sy = max(xs) - min(xs), max(ys) - min(ys)
        e = (FILL_DAY if not ev else FILL_EVENING) * sx * sy
        col = (1.0, 0.97, 0.92) if not ev else WARM
        area_light("fill_" + r["name"], ((min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, H - 0.02),
                   (0, 0, 0), sx * 0.6, sy * 0.6, e, col)


def file_word(text, index=0, taken=()):
    """Lower case letters and digits joined by dashes, safe in a file name.

    An empty result becomes view and the camera number; a name already
    taken gets a number on the end so no picture overwrites another.
    """
    kept = "".join(c if c.isalnum() else " " for c in str(text).lower())
    word = "-".join(kept.split()) or "view" + str(index + 1)
    base, n = word, 2
    while word in taken:
        word, n = base + "-" + str(n), n + 1
    return word


NOT_SOLID = {"rug", "pillows", "pendant", "ceiling_fan"}
TALL = {"wardrobe", "floor_lamp", "plant"}
CAMERA_GAP = 0.1  # metres kept between the camera and any piece
VIEW_GAP = 0.3  # metres kept between the first steps of the view and a tall piece
VIEW_STEPS = (0.0, 0.5, 1.0, 1.5)  # metres along the view that must be clear


def inside_room(polygon, x, y):
    """True when the point x, y is inside the room outline."""
    hit = False
    for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


def footprint(f):
    """Plan area a piece covers, as x0, y0, x1, y1."""
    w, d = f.get("w"), f.get("d")
    if w is None or d is None:
        w, d = DEFAULT_SIZE.get(f["type"], (0.6, 0.6))
    if f.get("facing", "S") in ("E", "W"):
        w, d = d, w
    x, y = f["at"]
    return (x - w / 2, y - d / 2, x + w / 2, y + d / 2)


def camera_spot(polygon, furniture):
    """Pick a corner to stand in and the far corner to look at.

    The camera keeps clear of furniture, and of tall pieces like a wardrobe
    for the first steps of its view, so no picture is blocked or black.
    """
    xs = [x for x, _ in polygon]
    ys = [y for _, y in polygon]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    solid = [footprint(f) for f in furniture if f["type"] not in NOT_SOLID]
    tall = [footprint(f) for f in furniture if f["type"] in TALL]

    def inside(px, py, boxes, gap):
        return any(bx0 - gap <= px <= bx1 + gap and by0 - gap <= py <= by1 + gap
                   for bx0, by0, bx1, by1 in boxes)

    def clear(fx, fy, lx, ly):
        if not (inside_room(polygon, fx, fy) and inside_room(polygon, lx, ly)):
            return False
        if inside(fx, fy, solid, CAMERA_GAP):
            return False
        n = math.hypot(lx - fx, ly - fy) or 1.0
        return not any(inside(fx + (lx - fx) * s / n, fy + (ly - fy) * s / n, tall, VIEW_GAP)
                       for s in VIEW_STEPS)

    corners = [(x0 + 0.3, y1 - 0.3, x1 - 0.5, y0 + 0.5), (x1 - 0.3, y1 - 0.3, x0 + 0.5, y0 + 0.5),
               (x0 + 0.3, y0 + 0.3, x1 - 0.5, y1 - 0.5), (x1 - 0.3, y0 + 0.3, x0 + 0.5, y1 - 0.5)]
    spots = [(fx + ((x0 + x1) / 2 - fx) * k, fy + ((y0 + y1) / 2 - fy) * k, lx, ly)
             for k in (0.0, 0.25, 0.5) for fx, fy, lx, ly in corners]
    for fx, fy, lx, ly in spots:
        if clear(fx, fy, lx, ly):
            return [fx, fy], [lx, ly]
    # Nothing is clear: stand anywhere inside the room, looking across it.
    for fx, fy, lx, ly in spots:
        if inside_room(polygon, fx, fy) and inside_room(polygon, lx, ly):
            return [fx, fy], [lx, ly]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    return [mx, my], [corners[0][2], corners[0][3]]


def touches(polygon, piece):
    """True when the piece's centre or any corner of its footprint is in the room.

    The corners are pulled in a little, so a piece flush with a wall stays out
    of the room on the other side.
    """
    bx0, by0, bx1, by1 = footprint(piece)
    bx0, by0, bx1, by1 = bx0 + 0.05, by0 + 0.05, bx1 - 0.05, by1 - 0.05
    points = [piece["at"], (bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)]
    return any(inside_room(polygon, x, y) for x, y in points)


def auto_cameras(plan):
    cams = []
    for r in plan["rooms"]:
        here = [f for f in plan.get("furniture", []) if touches(r["polygon"], f)]
        (fx, fy), (lx, ly) = camera_spot(r["polygon"], here)
        cams.append({"name": file_word(r["name"], len(cams), [c["name"] for c in cams]),
                     "from": [fx, fy, 1.5], "look": [lx, ly, 0.9], "lens": 18})
    return cams


def pick_cameras(cams, camera):
    """The cameras asked for, by one name or a list, in the order given."""
    if camera is None or camera == "":
        return cams
    names = [camera] if isinstance(camera, str) else list(dict.fromkeys(camera))
    if not names:
        raise ValueError("The camera list is empty. Leave it out to render every camera.")
    by_name = {c["name"]: c for c in cams}
    missing = [n for n in names if n not in by_name]
    if missing:
        raise ValueError("No camera named " + ", ".join(repr(n) for n in missing)
                         + ". The plan has: " + ", ".join(by_name))
    return [by_name[n] for n in names]


def overview_camera(plan):
    xs = [x for r in plan["rooms"] for x, _ in r["polygon"]]
    ys = [y for r in plan["rooms"] for _, y in r["polygon"]]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    return {"name": "overview", "from": [cx - span * 0.32, max(ys) + span * 0.62, span * 1.05],
            "look": [cx, cy + span * 0.04, 0], "lens": 30}


def set_camera(c):
    cam = bpy.data.cameras.new(c["name"])
    cam.lens = c.get("lens", 20)
    cam.clip_start = 0.05
    ob = bpy.data.objects.new(c["name"], cam)
    COLL.objects.link(ob)
    fx, fy, fz = c["from"]
    lx, ly, lz = c["look"]
    ob.location = (fx, -fy, fz)
    ob.rotation_euler = (Vector((lx, -ly, lz)) - Vector((fx, -fy, fz))).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = ob
    return ob


def flat_lay(st):
    """Top-down board of the style's materials, like a mood board swatch photo."""
    board = mat("plain", hx("efece6"), 0.8)
    box("board", (2.6, 2.0, 0.02), (0, 0, -0.01), board)
    box("paint", (0.5, 0.65, 0.01), (-0.65, 0.25, 0.005), st.wall)
    box("paint2", (0.5, 0.65, 0.01), (-0.5, 0.15, 0.015), st.feature)
    box("wood", (0.9, 0.22, 0.03), (0.05, 0.4, 0.015), st.wood)
    box("floor", (0.45, 0.45, 0.02), (0.65, 0.3, 0.01), mat("cement", st.c["floor"], 0.55))
    box("fabric", (0.45, 0.4, 0.03), (-0.1, -0.15, 0.015), st.fabric, bevel=0.012)
    box("rug", (0.5, 0.35, 0.02), (0.45, -0.3, 0.01), mat("rug", st.c["rug"], 0.95, pattern=st.s.get("rug", "plain"), c2=st.c.get("accent2")))
    cyl("metal", 0.03, 0.7, (-0.15, -0.5, 0.03), st.metal, rot=(0, math.pi / 2, 0.15))
    for i, key in enumerate(("accent1", "accent2", "pad")):
        cyl("chip" + str(i), 0.09, 0.01, (-0.75 + i * 0.22, -0.42, 0.005), mat("plain", st.c[key], 0.7))
    ball("stone", 0.08, (0.85, -0.45, 0.05), st.stone, scale=(1.2, 1, 0.6))
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 3.0
    sun.angle = math.radians(8)
    so = bpy.data.objects.new("sun", sun)
    COLL.objects.link(so)
    so.rotation_euler = (math.radians(25), math.radians(-20), 0)
    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    cam = bpy.data.cameras.new("flat")
    cam.type = "ORTHO"
    cam.ortho_scale = 2.05
    ob = bpy.data.objects.new("flat", cam)
    COLL.objects.link(ob)
    ob.location = (0, 0, 3)
    bpy.context.scene.camera = ob


def reset():
    global COLL
    _MATS.clear()
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.lights, bpy.data.cameras,
                 bpy.data.materials, bpy.data.worlds):
        for item in list(coll):
            coll.remove(item)
    scene = bpy.context.scene
    COLL = bpy.data.collections.get("Interior") or bpy.data.collections.new("Interior")
    if COLL.name not in scene.collection.children:
        scene.collection.children.link(COLL)
    return scene


def configure_render(scene, size, samples):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 3
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.blur_glossy = 1.0
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.0


def render(plan, style="japandi", styles=None, out="renders", size=(1200, 800), samples=96,
           camera=None, evening=False, flat=False, overview=False, hide=(), exposure=0.0,
           build_only=False, save_blend=None):
    """Build the scene and render it. Returns the paths of the pictures written."""
    if isinstance(size, str) or isinstance(hide, str):
        raise TypeError("size must be two numbers and hide a list of layer names, not text")
    plan_data = json.loads(Path(plan).read_text(encoding="utf-8"))
    presets = json.loads(Path(styles or DEFAULT_STYLES).read_text(encoding="utf-8"))
    if style not in presets:
        raise ValueError("Unknown style " + repr(style) + ". Pick one of: " + ", ".join(presets))
    ev = bool(evening)
    scene = reset()
    st = Style(presets[style])
    configure_render(scene, (int(size[0]), int(size[1])), samples)
    scene.view_settings.exposure = exposure
    out_dir = Path(out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    if flat:
        flat_lay(st)
        scene.render.resolution_y = scene.render.resolution_x * 7 // 10
        jobs = [("flat", None)]
    else:
        windows, H = build_walls(plan_data, st, ev)
        build_rooms(plan_data, st, H, ceiling=not overview)
        build_furniture(plan_data, st, H, ev, set(hide))
        build_lights(plan_data, st, windows, H, ev)
        cams = plan_data.get("cameras") or auto_cameras(plan_data)
        if overview:
            cams = [overview_camera(plan_data)]
        else:
            cams = pick_cameras(cams, camera)
        jobs = [(c["name"], c) for c in cams]
    taken = []
    for k, (name, cam) in enumerate(jobs):
        taken.append(file_word(name, k, taken))
        if cam:
            set_camera(cam)
        if build_only:
            continue
        stem = str(out_dir / (style + "-" + taken[-1] + ("-evening" if ev else "")))
        scene.render.filepath = stem
        scene.render.use_file_extension = True
        bpy.ops.render.render(write_still=True)
        written.append(stem + scene.render.file_extension)
    if save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(save_blend).resolve()))
    return written
```
