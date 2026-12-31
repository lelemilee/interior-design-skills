# `render_room.py`

Save the code block below as `render_room.py` in your tools folder (see Prepare the tools in SKILL.md). Copy it exactly: it is 1533 lines long. It builds the scene (walls with windows and doors, floors, furniture, lights, cameras) and renders with Cycles. It reads `styles.json` from the same folder.

```python
"""Render a plan JSON as an interior in Blender, in one of the style presets.

Run inside Blender's Python: call render() with keyword arguments.
Each argument is described in SKILL.md.

Plan coordinates are metres with x to the right and y down the plan.
Blender gets (x, -y, z), so north on the plan (y = 0 side) is +Y in Blender.
"""
import datetime
import json
import math
import tempfile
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
BRIGHT = 0.42        # how bright the middle of a picture lit by real daylight should be
COMPASS = {"N": 0, "NE": 45, "E": 90, "SE": 135, "S": 180, "SW": 225, "W": 270, "NW": 315}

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
_WOOD = {}  # colour and roughness of each wood material, by its name


def along(material, size):
    """The same wood with its grain along the longest side of the piece."""
    if material is None or material.name not in _WOOD:
        return material
    color, rough = _WOOD[material.name]
    return mat("wood", color, rough, axis=max(range(3), key=lambda i: size[i]))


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
        axis = k.get("axis", 2 if k.get("vertical") else 0)
        vec = _coords(nt, tuple(1.2 if i == axis else 34.0 for i in range(3)))
        _WOOD[m.name] = (tuple(color), rough)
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
        # A pane is one thin sheet, so only the side facing the camera reflects.
        back = nt.nodes.new("ShaderNodeNewGeometry")
        front_only = nt.nodes.new("ShaderNodeMath")
        front_only.operation = "MULTIPLY"
        flip = nt.nodes.new("ShaderNodeMath")
        flip.operation = "SUBTRACT"
        flip.inputs[0].default_value = 1.0
        nt.links.new(back.outputs["Backfacing"], flip.inputs[1])
        nt.links.new(fr.outputs[0], front_only.inputs[0])
        nt.links.new(flip.outputs[0], front_only.inputs[1])
        nt.links.new(front_only.outputs[0], mix.inputs[0])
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
        b = _brick(nt, shade(color, 0.92), shade(color, 1.06), shade(color, 0.6), 1.5, 0.12, 0.37, 0.0015)
        f = _noise(nt, _coords(nt, (1.5, 34.0, 2.0)), 1.5, 8.0)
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
    ob = _link(name, bm, along(material, size), loc, rot, parent, bevel, False)
    if material is not None and material.name in _WOOD:
        # Veneer: the two end faces get grain along their own longer side.
        end = max(range(3), key=lambda i: size[i])
        rest = [0.0 if i == end else size[i] for i in range(3)]
        ob.data.materials.append(along(material, rest))
        for f in ob.data.polygons:
            if abs(f.normal[end]) > 0.9:
                f.material_index = 1
    return ob


def cyl(name, r, h, loc, material, parent=None, rot=(0, 0, 0), r2=None, seg=40, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    for f in bm.faces:
        f.smooth = abs(f.normal.z) < 0.9  # smooth sides, flat caps
    return _link(name, bm, along(material, (2 * r, r, h)), loc, rot, parent, bevel, False)


def ball(name, r, loc, material, parent=None, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    return _link(name, bm, material, loc, (0, 0, 0), parent, 0.0, True)


def pillow(name, size, loc, material, parent=None, rot=(0, 0, 0), n=14):
    """A stuffed cushion: full in the middle, thin at the seams. Thickness is along Z."""
    bm = bmesh.new()
    rows = []
    for side in (1, -1):
        g = []
        for i in range(n + 1):
            for j in range(n + 1):
                a, b = 2 * i / n - 1, 2 * j / n - 1
                pinch = 1 - 0.06 * (1 - abs(a)) * abs(b) ** 6 - 0.06 * (1 - abs(b)) * abs(a) ** 6
                z = side * 0.5 * size[2] * ((1 - a ** 4) * (1 - b ** 4)) ** 0.5
                g.append(bm.verts.new((a * size[0] / 2 * pinch, b * size[1] / 2 * pinch, z)))
        rows.append(g)
        for i in range(n):
            for j in range(n):
                q = [g[i * (n + 1) + j], g[(i + 1) * (n + 1) + j], g[(i + 1) * (n + 1) + j + 1], g[i * (n + 1) + j + 1]]
                bm.faces.new(q if side > 0 else q[::-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    return _link(name, bm, material, loc, rot, parent, 0.0, True)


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
        pillow("pillow", (0.46, 0.46, 0.17), (x, d / 2 - 0.36, 0.655), mats[i], p,
               rot=(math.radians(72), 0, math.radians(8 * (1 if i % 2 else -1))))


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


def tv_console(p, st, w, d, ev, H=2.6, run=(-9.0, 9.0)):
    """run is how far the bare wall behind reaches to each side, so nothing hangs over an opening."""
    s = st.s
    box("console", (w, d, 0.42), (0, 0, 0.27), st.wood, p, bevel=0.006)
    for sx in (-1, 1):
        box("leg", (0.04, d - 0.06, 0.06), (sx * (w / 2 - 0.1), 0, 0.03), st.metal, p)
    back = d / 2 + 0.015
    wide = w / 2 + (0.5 if s.get("slats") or s.get("flutes") else 1.0)
    lo, hi = max(-wide, run[0]), min(wide, run[1])
    pw, mid = hi - lo, (lo + hi) / 2
    if pw < 0.3:
        pass  # a window or door right behind leaves no wall to dress
    elif s.get("slats"):
        box("panel", (pw, 0.02, H), (mid, back + 0.01, H / 2), st.dark, p)
        n = max(1, int(pw / 0.09))
        for i in range(n):
            box("slat", (0.045, 0.03, H - 0.02), (lo + pw / n * (i + 0.5), back - 0.01, H / 2), st.wood_v, p)
    elif s.get("flutes"):
        box("panel", (pw, 0.02, H), (mid, back + 0.01, H / 2), st.feature, p)
        n = max(1, int(pw / 0.06))
        for i in range(n):
            cyl("flute", 0.025, H - 0.02, (lo + pw / n * (i + 0.5), back - 0.005, H / 2), st.feature, p, seg=12)
    elif s.get("feature_wall") or s.get("limewash") or s.get("two_tone"):
        h = 1.2 if s.get("two_tone") else H
        box("panel", (pw, 0.02, h), (mid, back, h / 2), st.feature, p)
    box("tv", (1.4, 0.04, 0.8), (0, back - 0.04, 1.25), st.dark, p, bevel=0.005)
    if s.get("light_frames"):
        for sx in (-1, 1):
            if not run[0] < sx * (w / 2 + 0.25) - 0.25 < sx * (w / 2 + 0.25) + 0.25 < run[1]:
                continue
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


def gaps(lo, hi, holes, least=0.02):
    """The parts of lo to hi that no hole covers, leaving out slivers."""
    out, cur = [], lo
    for a, b in sorted(holes):
        if min(a, hi) - cur >= least:
            out.append((cur, min(a, hi)))
        cur = max(cur, b)
    if hi - cur >= least:
        out.append((cur, hi))
    return out


def hob_place(w, holes):
    """Where the hob and the sink go: the hob clear of any window, the sink on the other side.

    The hob is None on a short counter, and hood is False when a window leaves no wall for one.
    """
    if w < 1.3:
        return None, 0.0, False
    for x in (w / 4, -w / 4):
        if gaps(x - 0.3, x + 0.3, [h[:2] for h in holes if h[3] > 1.5]) == [(x - 0.3, x + 0.3)]:
            return x, -x, True
    return w / 4, -w / 4, False


def counter(p, st, w, d, ev, H=2.6, holes=()):
    """holes are the openings in the wall behind: x from, x to, bottom, top."""
    body = st.white if st.s.get("sofa") != "frame" else st.wood
    box("base", (w, d - 0.02, 0.76), (0, 0.01, 0.48), body, p)
    box("plinth", (w - 0.02, d - 0.08, 0.1), (0, 0.03, 0.05), st.dark, p)
    box("top", (w + 0.02, d + 0.02, 0.04), (0, -0.01, 0.88), st.stone, p)
    tile = mat("tile", st.c["accent2"], 0.3)
    for a, b in gaps(-w / 2, w / 2, [h[:2] for h in holes]):
        box("splash", (b - a, 0.02, 0.6), ((a + b) / 2, d / 2 - 0.01, 1.2), tile, p)
    for a, b, low, high in holes:
        a, b = max(a, -w / 2), min(b, w / 2)
        if low > 0.92 and b > a:
            box("splash", (b - a, 0.02, min(low, 1.5) - 0.9), ((a + b) / 2, d / 2 - 0.01, (min(low, 1.5) + 0.9) / 2), tile, p)
    hob, sink, hood = hob_place(w, holes)
    # Wall cabinets keep clear of windows and of the hood.
    taken = [(h[0] - 0.05, h[1] + 0.05) for h in holes if h[3] > 1.5] + ([(hob - 0.3, hob + 0.3)] if hood else [])
    for a, b in gaps(-w / 2, w / 2, taken, 0.3):
        n = max(1, round((b - a) / 0.5))
        u = (b - a) / n
        for i in range(n):
            box("upper", (u - 0.004, 0.35, 0.7), (a + u * (i + 0.5), d / 2 - 0.175, 1.85), body, p, bevel=0.002)
    if hood:
        # The hood hangs 0.76 m above the hob.
        box("hood", (0.6, 0.45, 0.06), (hob, d / 2 - 0.225, 1.70), st.metal, p)
        box("chimney", (0.592, 0.35, 0.47), (hob, d / 2 - 0.175, 1.965), body, p)
    if hob is not None:
        box("hob", (0.6, 0.5, 0.01), (hob, -0.02, 0.905), st.dark, p)
    box("sink", (min(0.6, w - 0.1), 0.4, 0.02), (sink, -0.02, 0.895), st.metal, p)
    rod("tap", (sink, d / 2 - 0.08, 0.9), (sink, d / 2 - 0.08, 1.12), 0.012, st.metal, p)
    rod("spout", (sink, d / 2 - 0.08, 1.12), (sink, d / 2 - 0.26, 1.10), 0.01, st.metal, p)
    for i in range(1, round(w / 0.6)):
        box("gap", (0.004, 0.005, 0.74), (-w / 2 + w / round(w / 0.6) * i, -d / 2 + 0.018, 0.48), st.dark, p)


def island(p, st, w, d, ev):
    # The base meets the top, and leaves up to 0.4 m of knee room for the stools.
    base = max(d - 0.42, min(d - 0.1, 0.4))  # a shallow island gives up knee room to stay steady
    box("base", (w - 0.06, base, 0.88), (0, (d - base) / 2 - 0.01, 0.44), st.wood, p)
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
    box("back", (0.43, 0.025, 0.24), (0, 0.225, 0.78), st.wood, p, rot=(math.radians(-6), 0, 0), bevel=0.01)
    for sx in (-1, 1):
        rod("post", (sx * 0.19, 0.195, 0.44), (sx * 0.19, 0.225, 0.8), 0.013, st.wood, p)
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
    box("frame", (w + 0.06, d - 0.02, 0.28), (0, 0, 0.16), st.wood, p, bevel=0.01)
    box("mattress", (w - 0.04, d - 0.14, 0.22), (0, -0.04, 0.4), st.white, p, bevel=0.04)
    box("cover", (w + 0.02, d * 0.62, 0.06), (0, -d / 2 + d * 0.31, 0.53), st.linen, p, bevel=0.03)
    box("throw", (w + 0.04, 0.35, 0.07), (0, -d / 2 + 0.3, 0.55), st.a1, p, bevel=0.03)
    for sx in (-1, 1):
        pillow("pillow", (w / 2 - 0.08, 0.48, 0.2), (sx * w / 4, d / 2 - 0.34, 0.6), st.white, p, rot=(math.radians(14), 0, 0))
        pillow("pillow", (0.45, 0.45, 0.16), (sx * w / 5, d / 2 - 0.5, 0.72), st.a1, p, rot=(math.radians(58), 0, 0))
    box("head", (w + 0.1, 0.08, 0.75), (0, d / 2 - 0.045, 0.62), st.fabric, p, bevel=0.03)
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
        pillow("pillow", (w - 0.25, 0.42, 0.18), (0, sy * (d / 2 - 0.3), 0.53), st.a2, p)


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

def shown(plan, hide=()):
    """The plan without the hidden layers, and without walls that have no length."""
    return dict(plan, walls=[w for w in plan["walls"] if math.dist(w["from"], w["to"]) > 0.001],
                furniture=[f for f in plan.get("furniture", []) if f.get("layer") not in hide])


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
            if z0 == 0 and s1 - s0 > 0.05:
                box("skirting", (s1 - s0, t + 0.024, 0.08 + i * 0.0007), (c.x, c.y, 0.04 + i * 0.00035), st.white, rot=(0, 0, ang))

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
                    box("wframe", (0.04, t * 0.5, head - sill - 0.08), (p.x, p.y, (sill + head) / 2), frame, rot=(0, 0, ang))
                if w.get("structural"):
                    # Daylight comes in on the side with a room. Going by the middle of the home fails in an L shape.
                    rooms = [k for k in (1, -1) if room_side(plan, w, o, k)]
                    way = n * -rooms[0] if len(rooms) == 1 else inward
                    windows.append((c, way, ang, s1 - s0, head - sill, (sill + head) / 2, t))
            elif o["kind"] == "door":
                c = a + u * ((s0 + s1) / 2)
                for q in (s0 + 0.02, s1 - 0.02):
                    e = a + u * q
                    box("frame", (0.04, t + 0.04, head - 0.04), (e.x, e.y, head / 2 - 0.02), st.white, rot=(0, 0, ang))
                box("frame", (s1 - s0, t + 0.04, 0.04), (c.x, c.y, head - 0.02), st.white, rot=(0, 0, ang))
                leaf = None if w.get("structural") else door_leaf(plan, w, o)
                if leaf:  # stands open, from the hinge to its free edge
                    p, q = (Vector((x, -y)) for x, y in leaf)
                else:  # shut
                    p, q = a + u * (s0 + 0.045), a + u * (s1 - 0.045)
                door(st, p, q, head)
            cur = s1
        piece(cur, L + ext + 0.002, 0, H)
    return windows, H


def door(st, hinge, edge, head):
    """A door leaf with a handle on both faces."""
    mid, along_ = (hinge + edge) / 2, edge - hinge
    p = empty("leaf", (mid.x, mid.y, 0), math.atan2(along_.y, along_.x))
    wide = along_.length
    box("door", (wide, 0.04, head - 0.05), (0, 0, head / 2 - 0.02), st.wood_v, p, bevel=0.002)
    x = wide / 2 - 0.07
    for k in (1, -1):
        rod("handle", (x, 0, 1.0), (x, k * 0.06, 1.0), 0.009, st.metal, p)
        rod("handle", (x, k * 0.06, 1.0), (x - 0.12, k * 0.06, 1.0), 0.009, st.metal, p)


def build_rooms(plan, st, H, ceiling=True):
    floor_mats = {
        "cement": mat("cement", st.c["floor"], 0.55),
        "wood": mat("plank", st.c["wood"], 0.45),
        "tile": mat("tile", hx("dcd9d2"), 0.35),
        "carpet": mat("fabric", st.c["rug"], 0.95),
    }
    for r in plan["rooms"]:
        poly_floor("floor_" + r["name"], r["polygon"], 0.0, floor_mats.get(r.get("floor", "cement"), floor_mats["cement"]))
    strips = covered(plan)
    slab("slab", strips, -0.01, floor_mats["cement"])  # closes the gap under doorways
    if ceiling:
        c = slab("ceiling", strips, H, st.ceiling)
        for f in c.data.polygons:
            f.flip()


def slab(name, strips, z, material):
    bm = bmesh.new()
    for x0, y0, x1, y1 in strips:
        bm.faces.new([bm.verts.new((x, -y, z)) for x, y in ((x0, y1), (x1, y1), (x1, y0), (x0, y0))])
    return _link(name, bm, material, (0, 0, 0), (0, 0, 0), None, 0.0, False)


def behind(plan, x, y, rot, d):
    """Openings in the wall behind a piece, in the piece's own space: x from, x to, bottom, top."""
    out = []
    for w in plan["walls"]:
        (ax, ay), (bx, by) = w["from"], w["to"]
        n = math.hypot(bx - ax, by - ay)
        for o in w.get("openings", []):
            ends = []
            for s in (o["at"], o["at"] + o["width"]):
                # From the plan, where y runs down, to the piece's space.
                dx, dy = ax + (bx - ax) * s / n - x, y - ay - (by - ay) * s / n
                ends.append((dx * math.cos(rot) + dy * math.sin(rot), dy * math.cos(rot) - dx * math.sin(rot)))
            if all(d / 2 - 0.05 < e[1] < d / 2 + 0.35 for e in ends):
                x0, x1 = sorted(e[0] for e in ends)
                out.append((x0, x1, o.get("sill", 0.9) if o["kind"] == "window" else 0.0, o.get("head", 2.1)))
    return out


def wall_near(plan, x, y, slack):
    """What is at a point: wall for a solid part of a wall, gap for an opening in one, or None."""
    found = None
    for w in plan["walls"]:
        (ax, ay), (bx, by) = w["from"], w["to"]
        n = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / n, (by - ay) / n
        s, off = (x - ax) * ux + (y - ay) * uy, abs((y - ay) * ux - (x - ax) * uy)
        half = w.get("thickness", 0.15) / 2
        if off <= half + slack and -half <= s <= n + half:
            if any(o["at"] <= s <= o["at"] + o["width"] for o in w.get("openings", [])):
                found = "gap"
            else:
                return "wall"
    return found


def bare_wall(plan, x, y, rot, d, most=3.0):
    """How far the wall behind a piece runs to each side before an opening, its end or a corner."""
    def at(a, b):
        return x + a * math.cos(rot) - b * math.sin(rot), y - a * math.sin(rot) - b * math.cos(rot)

    back = next((d / 2 + b / 100 for b in range(2, 36, 3) if wall_near(plan, *at(0, d / 2 + b / 100), 0.0)), None)
    if back is None:
        return -most, most  # it stands free in the room
    back += 0.03
    reach = []
    for side in (-1, 1):
        a = 0.0
        while a < most:
            step = side * (a + 0.02)
            if wall_near(plan, *at(step, back), 0.03) != "wall" or wall_near(plan, *at(step, d / 2 - 0.1), 0.0) == "wall":
                break
            a += 0.02
        reach.append(side * a)
    return tuple(reach)


def build_furniture(plan, st, H, ev):
    for i, f in enumerate(plan.get("furniture", [])):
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
            turn = FACING.get(f.get("facing", "S"), 0.0)
            more = {"tv_console": lambda: {"run": bare_wall(plan, x, y, turn, d)},
                    "counter": lambda: {"holes": behind(plan, x, y, turn, d)}}.get(t, dict)()
            build = BUILDERS[t]
            build(p, st, w, d, ev, H=H, **more)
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


def number(name, value, wanted="a number"):
    """A site value as a number. None stays None, for a value the plan leaves out."""
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        raise ValueError("The plan's site has " + repr(value) + " for " + name + ". Use " + wanted + ".") from None


def read_site(plan):
    """The plan's site block with the gaps filled in, or None when daylight cannot be worked out.

    Only the direction the top of the plan faces and the latitude have no sensible stand-in.
    """
    site = plan.get("site")
    if not site:
        return None
    if not isinstance(site, dict):
        raise ValueError("The plan's site must be a block of named values, such as top_faces and latitude.")
    site = {k: number(k, v) if k in ("latitude", "longitude", "utc_hours", "floor") else v for k, v in site.items()}
    facing = site.get("top_faces")
    if facing is not None:
        facing = COMPASS.get(str(facing).strip().upper(), facing)
        facing = number("top_faces", facing, "degrees from north or one of " + ", ".join(COMPASS))
    missing = [what for what, v in (("the direction the top of the plan faces", facing), ("the latitude", site.get("latitude"))) if v is None]
    if missing:
        print("No real daylight: the plan's site leaves out " + " and ".join(missing) + ". The sun shines through the biggest window instead.")
        return None
    lon, utc = site.get("longitude"), site.get("utc_hours")
    if utc is None:
        utc = round((lon or 0) / 15)
    if lon is None:
        lon = 15 * utc
    try:
        day = datetime.date.fromisoformat(site.get("date") or "2026-03-21")
        clock = datetime.time.fromisoformat(site.get("time") or "10:00")
    except (TypeError, ValueError):
        raise ValueError("The plan's site needs a date like 2026-03-21 and a time like 10:00.") from None
    return {"top_faces": float(facing), "latitude": float(site["latitude"]), "longitude": float(lon), "utc_hours": float(utc),
            "day": day.timetuple().tm_yday, "clock": clock.hour + clock.minute / 60, "floor": max(1, site.get("floor") or 1)}


def sun_position(site):
    """Height of the sun and its compass bearing, in degrees."""
    b = math.radians(360 / 365 * (site["day"] - 81))
    drift = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)  # minutes a sundial runs ahead
    solar = site["clock"] + (4 * (site["longitude"] - 15 * site["utc_hours"]) + drift) / 60
    tilt, lat, turn = math.radians(23.45 * math.sin(b)), math.radians(site["latitude"]), math.radians(15 * (solar - 12))
    up = math.asin(math.sin(lat) * math.sin(tilt) + math.cos(lat) * math.cos(tilt) * math.cos(turn))
    bearing = math.atan2(-math.sin(turn) * math.cos(tilt), math.cos(lat) * math.sin(tilt) - math.sin(lat) * math.cos(tilt) * math.cos(turn))
    return math.degrees(up), math.degrees(bearing) % 360


def new_world():
    """A fresh background for the scene. Returns its nodes, which Blender 4 only makes when asked."""
    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    return world.node_tree


def daylight(plan, windows, H, site):
    """Light the home with a real sky and sun for its place, date and time.

    A room with no window of its own gets its ceiling light switched on.
    """
    up, bearing = sun_position(site)
    if up < 1:
        raise ValueError("The sun is down at the date and time in the plan's site. Pick another time, or render an evening picture.")
    nt = new_world()
    sky = nt.nodes.new("ShaderNodeTexSky")
    for kind in ("MULTIPLE_SCATTERING", "NISHITA"):  # the newer name first, then the one in Blender 4
        try:
            sky.sky_type = kind
            break
        except TypeError:
            continue
    sky.sun_elevation = math.radians(up)
    sky.sun_rotation = math.radians(bearing - site["top_faces"])
    balance = nt.nodes.new("ShaderNodeVectorMath")
    balance.name = "balance"
    balance.operation = "MULTIPLY"
    balance.inputs[1].default_value = (1, 1, 1)
    nt.links.new(sky.outputs[0], balance.inputs[0])
    nt.links.new(balance.outputs[0], nt.nodes.get("Background").inputs["Color"])
    for k, (c, inward, ang, ww, wh, zc, t) in enumerate(windows):
        # A portal gives no light. It tells Cycles where the sky comes in, so pictures are less noisy.
        loc = c - inward * (t / 2 + 0.03)
        portal = area_light("portal" + str(k), (loc.x, loc.y, zc), (math.pi / 2, 0, math.atan2(-inward.x, inward.y)), ww, wh, 1.0)
        portal.data.cycles.is_portal = True
    lit = [c + inward * (t / 2 + 0.2) for c, inward, ang, ww, wh, zc, t in windows]
    for room in plan["rooms"]:
        if not any(inside_room(room["polygon"], p.x, -p.y) for p in lit):
            ceiling_fill(room, H, FILL_DAY, (1.0, 0.97, 0.92))
    outside(plan, -3.0 * (site["floor"] - 1) - 0.2)


def outside(plan, ground):
    """A plain made-up view: ground and a few buildings well away from the home."""
    ends = [p for r in plan["rooms"] for p in r["polygon"]]
    x0, x1 = min(p[0] for p in ends), max(p[0] for p in ends)
    y0, y1 = min(p[1] for p in ends), max(p[1] for p in ends)
    cx, cy = (x0 + x1) / 2, -(y0 + y1) / 2
    rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
    box("ground", (9000, 9000, 0.1), (cx, cy, ground - 0.05), mat("plain", hx("8a887c"), 0.95))
    paint, band = mat("plain", hx("d9d3c7"), 0.9), mat("plain", hx("6f7f8a"), 0.3)
    for dx, dy, w, d, h in ((-35, ry + 90, 70, 14, 30), (55, ry + 115, 50, 14, 38), (rx + 110, -16, 14, 80, 32),
                            (-rx - 100, 25, 14, 60, 34), (-10, -ry - 85, 80, 14, 28)):
        parts = [box("block", (w, d, h), (cx + dx, cy + dy, ground + h / 2), paint)]
        parts += [box("band", (w + 0.2, d + 0.2, 1.2), (cx + dx, cy + dy, ground + n * 3 + 1.9), band) for n in range(h // 3)]
        for part in parts:
            part.visible_shadow = False  # made-up buildings must not take away real sun


def meter(scene):
    """Set exposure and white balance the way a camera does, from a tiny first picture."""
    r = scene.render
    keep = (r.resolution_x, r.resolution_y, scene.cycles.samples, r.filepath, r.use_file_extension)
    depth = r.image_settings.color_depth
    balance = scene.world.node_tree.nodes["balance"]
    balance.inputs[1].default_value = (1, 1, 1)
    with tempfile.TemporaryDirectory() as folder:
        r.resolution_x, r.resolution_y, scene.cycles.samples = 96, 64, 64
        r.filepath, r.use_file_extension = str(Path(folder) / "meter"), False
        r.image_settings.file_format = "OPEN_EXR"
        bpy.ops.render.render(write_still=True)
        picture = bpy.data.images.load(r.filepath)
        px = list(picture.pixels)
        bpy.data.images.remove(picture)
    r.image_settings.file_format = "PNG"
    r.image_settings.color_depth = depth  # the first picture is stored in more detail, the real one need not be
    r.resolution_x, r.resolution_y, scene.cycles.samples, r.filepath, r.use_file_extension = keep
    gain, scene.view_settings.exposure = expose([px[i:i + 3] for i in range(0, len(px), 4)])
    balance.inputs[1].default_value = gain


def expose(pixels, want=BRIGHT, share=0.5):
    """White balance gains and exposure in stops for a picture given as linear colours.

    The darkest twentieth and the brightest part, mostly windows, do not count.
    Only a share of a colour cast is taken out, so a warm room stays warm.
    """
    def light(p):
        return 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]

    ranked = sorted(pixels, key=light)
    ranked = ranked[len(ranked) // 20: max(len(ranked) * 17 // 20, len(ranked) // 20 + 1)]
    mean = [sum(p[k] for p in ranked) / len(ranked) + 1e-6 for k in range(3)]
    gain = tuple((light(mean) / m) ** share for m in mean)
    level = math.exp(sum(math.log(max(light([v * g for v, g in zip(p, gain)]), 1e-6)) for p in ranked) / len(ranked))
    return gain, math.log2(want / level)


def ceiling_fill(room, H, watts, color):
    xs = [x for x, _ in room["polygon"]]
    ys = [y for _, y in room["polygon"]]
    sx, sy = max(xs) - min(xs), max(ys) - min(ys)
    area_light("fill_" + room["name"], ((min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, H - 0.02),
               (0, 0, 0), sx * 0.6, sy * 0.6, watts * sx * sy, color)


def build_lights(plan, st, windows, H, ev, site=None):
    """The studio light: a lamp in each window and a soft fill. With a site, the sun stands where it really would."""
    bg = new_world().nodes.get("Background")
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
        if site:
            up, bearing = sun_position(site)
            so.rotation_euler = (math.radians(max(up, 10) - 90), 0, math.radians(site["top_faces"] - bearing))
    for k, (c, inward, ang, ww, wh, zc, t) in enumerate(windows):
        if ev:
            continue
        loc = c + inward * (t / 2 + 0.03)
        rot_z = math.atan2(-inward.x, inward.y)
        area_light("window" + str(k), (loc.x, loc.y, zc), (math.pi / 2, 0, rot_z), ww, wh, WINDOW_W * ww * wh, (0.95, 0.97, 1.0))
    for r in plan["rooms"]:
        ceiling_fill(r, H, FILL_EVENING if ev else FILL_DAY, WARM if ev else (1.0, 0.97, 0.92))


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
TALL = {"wardrobe", "floor_lamp", "plant", "door_leaf"}
HALLS = ("hall", "corridor", "passage", "landing", "foyer", "entry", "entrance")
WIDE_DOOR = 1.2  # metres, a door wider than this has no single leaf that swings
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


def room_side(plan, wall, opening, side):
    """Name of the room on one side of an opening. side is 1 or -1, for the two sides of the wall."""
    (ax, ay), (bx, by) = wall["from"], wall["to"]
    n = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / n, (by - ay) / n
    s, off = opening["at"] + opening["width"] / 2, side * (wall.get("thickness", 0.15) / 2 + 0.2)
    x, y = ax + ux * s - uy * off, ay + uy * s + ux * off
    return next((r["name"] for r in plan["rooms"] if inside_room(r["polygon"], x, y)), None)


def is_hall(name):
    words = "".join(c if c.isalnum() else " " for c in name.lower()).split()
    return any(word.startswith(HALLS) for word in words)


def door_leaf(plan, wall, o):
    """Where an inner door stands when open, as its hinge and its free edge on the plan.

    The plan's opens_into and hinge decide when given. Otherwise the door opens
    into a room rather than a hall, on the side where it rests nearest a wall.
    A door that would hit furniture or a wall either way gives None, and is
    drawn shut. So is a wide one, which slides or has two leaves.
    """
    if o["width"] > WIDE_DOOR:
        return None
    (ax, ay), (bx, by) = wall["from"], wall["to"]
    n = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / n, (by - ay) / n
    half, wide = wall.get("thickness", 0.15) / 2 + 0.02, o["width"] - 0.09
    solid = [footprint(f) for f in plan.get("furniture", []) if f["type"] not in NOT_SOLID]
    cams = [c["from"] for c in plan.get("cameras", [])]
    found = []
    for side in (1, -1):
        room = room_side(plan, wall, o, side)
        if room is None or o.get("opens_into", room) != room:
            continue
        for hinge in ("start", "end"):
            if o.get("hinge") in ("start", "end") and o["hinge"] != hinge:
                continue
            s, way = (o["at"] + 0.065, 1) if hinge == "start" else (o["at"] + o["width"] - 0.065, -1)
            px, py = ax + ux * s - uy * side * half, ay + uy * s + ux * side * half

            def swept(turn, r):
                c, k = math.cos(math.radians(turn)) * way * r, math.sin(math.radians(turn)) * side * r
                return px + ux * c - uy * k, py + uy * c + ux * k

            path = [swept(turn, wide * k / 20) for turn in range(5, 91, 5) for k in range(1, 21)]
            if any(x0 < x < x1 and y0 < y < y1 for x, y in path for x0, y0, x1, y1 in solid):
                continue
            if any(wall_near({"walls": [v]}, x, y, -0.3 * v.get("thickness", 0.15)) == "wall"
                   for v in plan["walls"] if v is not wall for x, y in path):
                continue
            edge, mid = swept(90, wide), swept(90, wide / 2)
            if any(math.hypot(c[0] - x, c[1] - y) < 0.3 for c in cams for x, y in (swept(90, wide * k / 6) for k in range(7))):
                continue
            hall = is_hall(room)
            rest = min((wall_gap(v, *mid) for v in plan["walls"] if v is not wall), default=9.0)
            found.append(((hall, round(rest, 2)), ((px, py), edge)))
    return min(found)[1] if found else None


def wall_gap(wall, x, y):
    """Distance from a point to the centre line of a wall."""
    (ax, ay), (bx, by) = wall["from"], wall["to"]
    dx, dy = bx - ax, by - ay
    k = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / ((dx * dx + dy * dy) or 1.0)))
    return math.hypot(x - ax - dx * k, y - ay - dy * k)


def covered(plan, step=0.1):
    """The home seen from above as strips (x0, y0, x1, y1), leaving out any notch around it.

    It walks in from outside until it meets a wall. When the walls do not
    close, the room outlines decide.
    """
    ends = [p for w in plan["walls"] for p in (w["from"], w["to"])] + [p for r in plan["rooms"] for p in r["polygon"]]
    x0, y0 = min(p[0] for p in ends) - 3 * step, min(p[1] for p in ends) - 3 * step
    across = int((max(p[0] for p in ends) - x0) / step) + 4
    down = int((max(p[1] for p in ends) - y0) / step) + 4
    wall = {(i, j) for i in range(across) for j in range(down)
            if any(wall_gap(w, x0 + (i + 0.5) * step, y0 + (j + 0.5) * step) < step * 0.75 for w in plan["walls"])}
    outside, queue = {(0, 0)}, [(0, 0)]
    while queue:
        i, j = queue.pop()
        for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if 0 <= q[0] < across and 0 <= q[1] < down and q not in outside and q not in wall:
                outside.add(q)
                queue.append(q)
    strips = []
    for j in range(down):
        start = None
        for i in range(across + 1):
            x, y = x0 + (i + 0.5) * step, y0 + (j + 0.5) * step
            under = i < across and ((i, j) not in outside or any(inside_room(r["polygon"], x, y) for r in plan["rooms"]))
            if under and start is None:
                start = i
            elif not under and start is not None:
                strips.append((x0 + start * step, y0 + j * step, x0 + i * step, y0 + (j + 1) * step))
                start = None
    return strips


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
    leaves = []
    for w in plan.get("walls", []):
        for o in w.get("openings", []):
            leaf = door_leaf(plan, w, o) if o["kind"] == "door" and not w.get("structural") else None
            if leaf:
                (ax, ay), (bx, by) = leaf
                leaves.append({"type": "door_leaf", "at": [(ax + bx) / 2, (ay + by) / 2],
                               "w": abs(ax - bx) + 0.1, "d": abs(ay - by) + 0.1})
    for r in plan["rooms"]:
        here = [f for f in plan.get("furniture", []) + leaves if touches(r["polygon"], f)]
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
    cam.clip_end = 9000
    ob = bpy.data.objects.new(c["name"], cam)
    COLL.objects.link(ob)
    fx, fy, fz = c["from"]
    lx, ly, lz = c["look"]
    ob.location = (fx, -fy, fz)
    run, drop = math.hypot(lx - fx, ly - fy), lz - fz
    if abs(drop) <= 0.35 * run:
        # Stay level and shift the lens, as architects' photographers do, so walls stand upright.
        cam.shift_y = drop / run * cam.lens / cam.sensor_width
        drop = 0.0
    ob.rotation_euler = Vector((lx - fx, fy - ly, drop)).to_track_quat("-Z", "Y").to_euler()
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
    new_world().nodes.get("Background").inputs["Strength"].default_value = 0.6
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
    _WOOD.clear()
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
    plan_data = shown(json.loads(Path(plan).read_text(encoding="utf-8")), hide)
    presets = json.loads(Path(styles or DEFAULT_STYLES).read_text(encoding="utf-8"))
    if style not in presets:
        raise ValueError("Unknown style " + repr(style) + ". Pick one of: " + ", ".join(presets))
    ev = bool(evening)
    site = None if ev or flat else read_site(plan_data)
    real = bool(site) and not overview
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
        build_furniture(plan_data, st, H, ev)
        if real:
            daylight(plan_data, windows, H, site)
        else:
            build_lights(plan_data, st, windows, H, ev, site)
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
        if real:
            meter(scene)
            scene.view_settings.exposure += exposure
        bpy.ops.render.render(write_still=True)
        written.append(stem + scene.render.file_extension)
    if save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(save_blend).resolve()))
    return written
```
