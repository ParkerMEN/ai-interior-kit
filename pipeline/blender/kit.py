"""Сборка сцены Blender из scene.json: стены, проёмы, мебель, свет, камеры.

Сторонних моделей и текстур нет: вся геометрия и материалы процедурные,
поэтому сцену можно свободно публиковать и менять.
Единицы — метры, X и Y как на плане, Z вверх.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

import os

LIGHT_K = 22.0          # перевод «физических» ватт в ватты Blender под выбранную экспозицию
SKY_BASE = float(os.environ.get("KIT_SKY", 0.6))
SUN_W = float(os.environ.get("KIT_SUN", 6.0))
MODES = {   # уровни групп света, небо, экспозиция и баланс белого кадра
    "day": {"spot": 0.18, "pendant": 0.35, "led": 0.6, "washer": 0.35, "sconce": 0.35, "sun": 1.0, "sky": 1.0,
            "exposure": -0.3, "wb": 5800},
    "evening": {"spot": 1.0, "pendant": 1.0, "led": 1.0, "washer": 1.0, "sconce": 1.0, "sun": 0.0, "sky": 0.04,
                "exposure": -0.9, "wb": 3700},
}
S: dict = {}
_MATS: dict = {}


# ---------------------------------------------------------------------------- общее
def load(path):
    global S
    S = json.loads(Path(path).read_text(encoding="utf-8"))
    return S


def argv_after_dashes():
    import sys
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h, k=1.0):
    h = h.lstrip("#")
    return tuple(min(1.0, lin(int(h[i:i + 2], 16) / 255.0) * k) for i in (0, 2, 4)) + (1.0,)


def kelvin_rgb(k):
    """Приближённый цвет чёрного тела, линейный RGB."""
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    return tuple(lin(max(0.0, min(255.0, v)) / 255.0) for v in (r, g, b))


def collection(name):
    col = bpy.data.collections.get(name)
    if not col:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def link(ob, col):
    collection(col).objects.link(ob)
    return ob


# ---------------------------------------------------------------------------- материалы
def _principled(m):
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    p = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if p is None:
        p = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"), None) or nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(p.outputs[0], out.inputs[0])
    return nt, p


def material(key, floor=False):
    name = key + ("__floor" if floor else "")
    if name in _MATS:
        return _MATS[name]
    cfg = S["materials"].get(key, {"color": "#BBBBBB", "rough": 0.7, "kind": "paint"})
    m = bpy.data.materials.new(name)
    nt, p = _principled(m)
    col = hex_lin(cfg["color"])
    kind = cfg.get("kind", "paint")
    p.inputs["Base Color"].default_value = col
    p.inputs["Roughness"].default_value = float(cfg.get("rough", 0.7))
    if kind in ("metal", "mirror"):
        p.inputs["Metallic"].default_value = 1.0
    if kind == "glass":
        p.inputs["Transmission Weight"].default_value = 1.0
        p.inputs["IOR"].default_value = 1.45
    if kind in ("ceramic", "screen", "stone"):
        p.inputs["Coat Weight"].default_value = 0.4
        p.inputs["Coat Roughness"].default_value = 0.08
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if kind == "wood":
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.2, 14.0, 14.0) if not floor else (0.6, 9.0, 1.0)
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 5.0
        noise.inputs["Detail"].default_value = 8.0
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.32
        ramp.color_ramp.elements[0].color = hex_lin(cfg["color"], 0.72)
        ramp.color_ramp.elements[1].position = 0.72
        ramp.color_ramp.elements[1].color = hex_lin(cfg["color"], 1.18)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
        nt.links.new(noise.outputs[0], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
        if floor:
            brick = nt.nodes.new("ShaderNodeTexBrick")
            brick.offset = 0.5
            brick.inputs["Scale"].default_value = 1.0
            brick.inputs["Mortar Size"].default_value = 0.0015
            brick.inputs["Brick Width"].default_value = 1.4
            brick.inputs["Row Height"].default_value = 0.16
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.25
            bump.inputs["Distance"].default_value = 0.002
            nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
            inv = nt.nodes.new("ShaderNodeInvert")
            nt.links.new(brick.outputs["Fac"], inv.inputs["Color"])
            nt.links.new(inv.outputs[0], bump.inputs["Height"])
            nt.links.new(bump.outputs[0], p.inputs["Normal"])
    elif kind == "tile" and floor:
        tw, th = [v / 1000.0 for v in cfg.get("tile", [600, 600])]
        brick = nt.nodes.new("ShaderNodeTexBrick")
        brick.offset = 0.0
        brick.inputs["Scale"].default_value = 1.0
        brick.inputs["Mortar Size"].default_value = 0.003
        brick.inputs["Brick Width"].default_value = tw
        brick.inputs["Row Height"].default_value = th
        brick.inputs["Color1"].default_value = col
        brick.inputs["Color2"].default_value = hex_lin(cfg["color"], 0.94)
        brick.inputs["Mortar"].default_value = hex_lin(cfg["color"], 0.55)
        nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
        nt.links.new(brick.outputs["Color"], p.inputs["Base Color"])
    elif kind == "fabric":
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 900.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.35
        bump.inputs["Distance"].default_value = 0.001
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs[0], p.inputs["Normal"])
        p.inputs["Sheen Weight"].default_value = 0.25
    m["kit_key"] = key
    m.diffuse_color = col
    _MATS[name] = m
    return m


def emission(name, rgb, strength):
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    nt, p = _principled(m)
    p.inputs["Base Color"].default_value = (0.9, 0.9, 0.9, 1.0)
    p.inputs["Emission Color"].default_value = tuple(rgb) + (1.0,)
    p.inputs["Emission Strength"].default_value = strength
    m["kit_emit"] = 1
    m["kit_emit_rgb"] = list(rgb)
    m["kit_emit_base"] = strength
    _MATS[name] = m
    return m


# ---------------------------------------------------------------------------- сборщик меша
class MB:
    """Копит коробки и цилиндры в один меш с несколькими материалами."""

    def __init__(self):
        self.bm = bmesh.new()
        self.mats = []

    def mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def box(self, x0, y0, z0, x1, y1, z1, mat, bevel=0.0, segs=2):
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        if z1 < z0:
            z0, z1 = z1, z0
        sx, sy, sz = max(x1 - x0, 1e-4), max(y1 - y0, 1e-4), max(z1 - z0, 1e-4)
        mtx = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
        verts = bmesh.ops.create_cube(self.bm, size=1.0, matrix=mtx)["verts"]
        faces = {f for v in verts for f in v.link_faces}
        if bevel > 0:
            b = min(bevel, sx * 0.45, sy * 0.45, sz * 0.45)
            edges = list({e for v in verts for e in v.link_edges})
            res = bmesh.ops.bevel(self.bm, geom=edges, offset=b, offset_type="OFFSET", segments=segs, profile=0.5,
                                  affect="EDGES", clamp_overlap=True)
            faces = {f for f in faces if f.is_valid} | set(res["faces"])
        idx = self.mi(mat)
        for f in faces:
            if f.is_valid:
                f.material_index = idx
        return self

    def cyl(self, cx, cy, z0, z1, r, mat, segs=28, axis="Z", r2=None):
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r,
                                    radius2=r if r2 is None else r2, depth=abs(z1 - z0))
        verts = res["verts"]
        if axis == "Z":
            m = Matrix.Translation((cx, cy, (z0 + z1) / 2))
        elif axis == "Y":
            m = Matrix.Translation((cx, (z0 + z1) / 2, cy)) @ Matrix.Rotation(math.radians(-90), 4, "X")
        else:
            m = Matrix.Translation(((z0 + z1) / 2, cx, cy)) @ Matrix.Rotation(math.radians(90), 4, "Y")
        bmesh.ops.transform(self.bm, matrix=m, verts=verts)
        idx = self.mi(mat)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = idx
            f.smooth = True
        return self

    def sphere(self, c, r, mat, sub=2, squash=1.0):
        verts = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=r,
                                           matrix=Matrix.Translation(c) @ Matrix.Diagonal((1, 1, squash, 1)))["verts"]
        idx = self.mi(mat)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = idx
            f.smooth = True
        return self

    def poly(self, pts, z, mat, up=True):
        vs = [self.bm.verts.new((x, y, z)) for x, y in (pts if up else list(reversed(pts)))]
        f = self.bm.faces.new(vs)
        f.material_index = self.mi(mat)
        return f

    def finish(self, name, col, smooth_angle=35.0):
        me = bpy.data.meshes.new(name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        if smooth_angle:
            try:
                me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
                me.set_sharp_from_angle(angle=math.radians(smooth_angle))
            except Exception:
                pass
        ob = bpy.data.objects.new(name, me)
        return link(ob, col)


# ---------------------------------------------------------------------------- архитектура
def _inside(pt, poly):
    x, y = pt
    c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            c = not c
    return c


def _seg_dist(p, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy or 1e-9)))
    return math.hypot(p[0] - ax - dx * t, p[1] - ay - dy * t)


def _room_at(pt, tol=0.32):
    best = None
    for r in S["rooms"]:
        poly = r["polygon"]
        if _inside(pt, poly):
            return r
        d = min(_seg_dist(pt, a, b) for a, b in zip(poly, poly[1:] + poly[:1]))
        if d < tol and (best is None or d < best[0]):
            best = (d, r)
    return best[1] if best else None


def build_arch():
    H = S["ceiling_h"]
    top = H + 0.12
    mb = MB()
    ext = material("ceiling")
    for w in S["walls"]:
        a, b = Vector(w["a"]), Vector(w["b"])
        L = (b - a).length
        u = (b - a) / L
        n = Vector((-u.y, u.x))
        cuts = []
        for o in S["openings"]:
            if o["wall"] != w["id"]:
                continue
            s = (Vector(o["center"]) - a).dot(u)
            cuts.append((s - o["width"] / 2, s + o["width"] / 2, o))
        cuts.sort(key=lambda c: c[0])
        spans, s = [], 0.0
        for c0, c1, o in cuts:
            if c0 - s > 1e-3:
                spans.append((s, c0, 0.0, top))
            if top - (o["sill"] + o["height"]) > 1e-3:
                spans.append((c0, c1, o["sill"] + o["height"], top))
            if o["sill"] > 1e-3:
                spans.append((c0, c1, 0.0, o["sill"]))
            s = c1
        if L - s > 1e-3:
            spans.append((s, L, 0.0, top))
        ang = math.atan2(u.y, u.x)
        mtx = Matrix.Translation((a.x, a.y, 0)) @ Matrix.Rotation(ang, 4, "Z")
        for s0, s1, z0, z1 in spans:
            verts = bmesh.ops.create_cube(mb.bm, size=1.0, matrix=mtx @ Matrix.Translation(((s0 + s1) / 2, 0, (z0 + z1) / 2))
                                          @ Matrix.Diagonal((s1 - s0, w["t"], z1 - z0, 1.0)))["verts"]
            for f in {f for v in verts for f in v.link_faces}:
                f.material_index = mb.mi(ext)
    mb.bm.normal_update()
    accents = {(a["room"], a["wall"]): a["material"] for a in S.get("accents", [])}
    for f in mb.bm.faces:
        c = f.calc_center_median()
        if abs(f.normal.z) > 0.5:
            continue
        probe = (c.x + f.normal.x * 0.04, c.y + f.normal.y * 0.04)
        room = _room_at(probe)
        if not room:
            continue
        key = room["walls"]
        poly = room["polygon"]
        for i, (p0, p1) in enumerate(zip(poly, poly[1:] + poly[:1])):
            if (room["id"], "ABCDEFGHJKLM"[i]) in accents and _seg_dist((c.x, c.y), p0, p1) < 0.03:
                key = accents[(room["id"], "ABCDEFGHJKLM"[i])]
        f.material_index = mb.mi(material(key))
    walls = mb.finish("walls", "arch", smooth_angle=0)
    walls["kit_group"] = "arch"

    mb = MB()
    for r in S["rooms"]:
        mb.poly(r["polygon"], 0.0, material(r["floor"], floor=True), up=True)
    for o in S["openings"]:
        if o["type"] == "window":
            continue
        c, u = Vector(o["center"]), Vector(o["u"])
        n = Vector((-u.y, u.x))
        hw, ht = o["width"] / 2, o["t"] / 2
        pts = [c - u * hw - n * ht, c + u * hw - n * ht, c + u * hw + n * ht, c - u * hw + n * ht]
        room = _room_at((c.x + n.x * (ht + 0.05), c.y + n.y * (ht + 0.05))) or _room_at((c.x - n.x * (ht + 0.05), c.y - n.y * (ht + 0.05)))
        mb.poly([(p.x, p.y) for p in pts], 0.0, material(room["floor"] if room else "ceiling", floor=True), up=True)
    floors = mb.finish("floors", "arch", smooth_angle=0)
    floors["kit_group"] = "arch"

    mb = MB()
    for r in S["rooms"]:
        mb.poly(r["polygon"], H, material("ceiling"), up=False)
    ceil = mb.finish("ceiling", "arch", smooth_angle=0)
    ceil["kit_group"] = "arch"
    ceil["kit_ceiling"] = 1
    return walls, floors, ceil


def build_openings():
    frame = material("door_leaf")
    metal = material("metal_dark")
    for o in S["openings"]:
        c, u = Vector(o["center"]), Vector(o["u"])
        ang = math.atan2(u.y, u.x)
        w, h, t = o["width"], o["height"], o["t"]
        if o["type"] == "window":
            mb = MB()
            z0, z1 = o["sill"], o["sill"] + h
            p = 0.055
            for x0, x1, a, b in ((-w / 2, w / 2, z0, z0 + p), (-w / 2, w / 2, z1 - p, z1), (-w / 2, -w / 2 + p, z0, z1),
                                 (w / 2 - p, w / 2, z0, z1), (-p / 2, p / 2, z0, z1)):
                mb.box(x0, -0.035, a, x1, 0.035, b, frame)
            mb.box(-w / 2 - 0.03, -t / 2 - 0.12, z0 - 0.035, w / 2 + 0.03, t / 2, z0, frame, bevel=0.006)
            ob = mb.finish(f"window_{o['id']}", "arch")
            ob.location, ob.rotation_euler.z = (c.x, c.y, 0), ang
            ob["kit_group"] = "arch"
            mb = MB()
            mb.box(-w / 2 + p, -0.004, z0 + p, w / 2 - p, 0.004, z1 - p, material("glass"))
            gl = mb.finish(f"glass_{o['id']}", "glass", smooth_angle=0)
            gl.location, gl.rotation_euler.z = (c.x, c.y, 0), ang
            gl["kit_group"] = "glass"
            gl.visible_shadow = False       # иначе стекло «съедает» солнце и небо: свет шёл бы только каустикой
            continue
        mb = MB()
        for side in (-1, 1):
            y0, y1 = side * (t / 2), side * (t / 2 + 0.012)
            mb.box(-w / 2 - 0.07, y0, 0, -w / 2, y1, h + 0.07, frame)
            mb.box(w / 2, y0, 0, w / 2 + 0.07, y1, h + 0.07, frame)
            mb.box(-w / 2, y0, h, w / 2, y1, h + 0.07, frame)
        ob = mb.finish(f"casing_{o['id']}", "arch")
        ob.location, ob.rotation_euler.z = (c.x, c.y, 0), ang
        ob["kit_group"] = "arch"
        if o["type"] != "door":
            continue
        hinge, latch = Vector(o["hinge"]), Vector(o["latch"])
        d = (latch - hinge).normalized()
        od = Vector(o["open_dir"])
        mb = MB()
        mb.box(0.006, -0.02, 0.008, w - 0.006, 0.02, h - 0.006, frame, bevel=0.003)
        for side in (-1, 1):
            mb.box(w - 0.11, side * 0.02, 0.98, w - 0.09, side * 0.07, 1.0, metal)
            mb.box(w - 0.22, side * 0.055, 0.98, w - 0.09, side * 0.07, 1.0, metal)
        leaf = mb.finish(f"door_{o['id']}", "doors")
        leaf.location = (hinge.x, hinge.y, 0)
        leaf.rotation_euler.z = math.atan2(d.y, d.x)
        leaf["kit_group"] = "doors"
        leaf["kit_door"] = o["id"]
        leaf["kit_door_sign"] = 1.0 if d.x * od.y - d.y * od.x > 0 else -1.0


# ---------------------------------------------------------------------------- мебель
def _rng(item):
    return random.Random(sum(ord(c) for c in item["id"]))


def build_item(it):
    w, d, h = it["size"]
    k = it["kind"]
    M = material(it["material"]) if it.get("material") else material("wall_warm")
    top = material(it["top"]) if it.get("top") else M
    metal, steel, dark = material("metal_dark"), material("metal_steel"), material("screen")
    P = it.get("params") or {}
    mb = MB()
    hw, hd = w / 2, d / 2

    def fronts(x0, x1, z0, z1, y, n, mat, gap=0.003, th=0.018):
        step = (x1 - x0) / n
        for i in range(n):
            mb.box(x0 + step * i + gap, y, z0 + gap, x0 + step * (i + 1) - gap, y + th, z1 - gap, mat, bevel=0.0015)

    if k == "kitchen_base":
        mb.box(-hw, -hd, 0.1, hw, hd - 0.04, h - 0.04, M)
        mb.box(-hw, -hd, 0.0, hw, hd - 0.09, 0.1, metal)
        fronts(-hw, hw, 0.1, h - 0.04, hd - 0.04, max(1, round(w / 0.6)), M)
        mb.box(-hw, -hd, h - 0.04, hw, hd + 0.015, h, top, bevel=0.003)
        mb.box(-hw, -hd, h, hw, -hd + 0.018, h + 0.58, material("tile_wall"))
        if "sink" in P:
            sx = -hw + P["sink"] / 1000.0
            mb.box(sx - 0.24, -hd + 0.09, h - 0.002, sx + 0.24, hd - 0.11, h + 0.004, steel)
            mb.box(sx - 0.20, -hd + 0.13, h + 0.004, sx + 0.20, hd - 0.15, h + 0.006, metal)
            mb.cyl(sx, -hd + 0.06, h, h + 0.28, 0.014, steel)
            mb.box(sx - 0.012, -hd + 0.06, h + 0.26, sx + 0.012, -hd + 0.22, h + 0.285, steel)
        if "hob" in P:
            hx = -hw + P["hob"] / 1000.0
            mb.box(hx - 0.29, -hd + 0.06, h, hx + 0.29, hd - 0.06, h + 0.006, dark)
    elif k == "kitchen_upper":
        mb.box(-hw, -hd, 0, hw, hd - 0.02, h, M)
        fronts(-hw, hw, 0, h, hd - 0.02, max(1, round(w / 0.6)), M)
    elif k == "kitchen_tall":
        mb.box(-hw, -hd, 0.1, hw, hd - 0.02, h, M)
        mb.box(-hw, -hd, 0.0, hw, hd - 0.09, 0.1, metal)
        half = w / 2
        fronts(-hw, -hw + half, 0.1, h, hd - 0.02, 1, M)
        fronts(-hw + half, hw, 0.1, 0.75, hd - 0.02, 1, M)
        fronts(-hw + half, hw, 1.37, h, hd - 0.02, 1, M)
        mb.box(-hw + half + 0.004, hd - 0.02, 0.76, hw - 0.004, hd - 0.004, 1.36, dark)
        mb.box(-hw + half + 0.05, hd - 0.004, 1.30, hw - 0.05, hd + 0.02, 1.315, steel)
    elif k in ("wardrobe", "washer_column"):
        mb.box(-hw, -hd, 0.0, hw, hd - 0.02, h, M)
        n = max(1, round(w / 0.55))
        if k == "washer_column":
            fronts(-hw, hw, 1.75, h, hd - 0.02, 1, M)
            for z in (0.48, 1.32):
                mb.box(-hw + 0.02, hd - 0.03, z - 0.42, hw - 0.02, hd - 0.004, z + 0.42, material("ceramic"), bevel=0.01)
                mb.cyl(0, z, hd - 0.006, hd + 0.012, 0.19, dark, axis="Y")
        else:
            fronts(-hw, hw, 0.06, h, hd - 0.02, n, M)
            mb.box(-hw, -hd, 0, hw, hd - 0.06, 0.06, metal)
    elif k == "table":
        mb.box(-hw, -hd, h - 0.04, hw, hd, h, M, bevel=0.004)
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.box(sx * (hw - 0.09), sy * (hd - 0.09), 0, sx * (hw - 0.04), sy * (hd - 0.04), h - 0.04, metal)
    elif k == "coffee_table":
        mb.box(-hw, -hd, h - 0.035, hw, hd, h, M, bevel=0.006)
        mb.box(-hw + 0.08, -hd + 0.08, 0, hw - 0.08, hd - 0.08, h - 0.035, metal)
    elif k == "chair":
        sh = 0.46
        mb.box(-hw + 0.02, -hd + 0.04, sh - 0.07, hw - 0.02, hd - 0.02, sh, M, bevel=0.022, segs=3)
        mb.box(-hw + 0.03, -hd + 0.02, sh, hw - 0.03, -hd + 0.09, h, M, bevel=0.022, segs=3)
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.cyl(sx * (hw - 0.05), sy * (hd - 0.07), 0, sh - 0.07, 0.013, metal, segs=10)
    elif k == "sofa":
        seat, arm = 0.42, 0.16
        mb.box(-hw, -hd, 0.07, hw, hd - 0.03, seat - 0.12, M, bevel=0.03, segs=3)
        mb.box(-hw, -hd, 0.07, hw, -hd + 0.2, h, M, bevel=0.05, segs=4)
        for sx in (-1, 1):
            mb.box(sx * hw, -hd, 0.07, sx * (hw - arm), hd - 0.03, seat + 0.2, M, bevel=0.05, segs=4)
        inner = (w - 2 * arm) / 2
        for i in range(2):
            x0 = -hw + arm + inner * i
            mb.box(x0 + 0.006, -hd + 0.2, seat - 0.13, x0 + inner - 0.006, hd, seat, M, bevel=0.045, segs=4)
            mb.box(x0 + 0.02, -hd + 0.17, seat, x0 + inner - 0.02, -hd + 0.36, h + 0.02, M, bevel=0.06, segs=4)
        acc = material("fabric_linen")
        mb.box(-hw + arm + 0.03, -hd + 0.33, seat + 0.01, -hw + arm + 0.45, -hd + 0.47, seat + 0.4, acc, bevel=0.06, segs=4)
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.box(sx * (hw - 0.1), sy * (hd - 0.12), 0, sx * (hw - 0.05), sy * (hd - 0.07), 0.07, metal)
    elif k == "bed":
        mat_h = 0.22
        mb.box(-hw, -hd + 0.06, 0.08, hw, hd, h - mat_h, M, bevel=0.02, segs=3)
        mb.box(-hw + 0.04, -hd + 0.08, h - mat_h, hw - 0.04, hd - 0.03, h + 0.02, material("fabric_linen"), bevel=0.05, segs=4)
        mb.box(-hw, -hd, 0.08, hw, -hd + 0.07, 1.05, M, bevel=0.03, segs=3)
        mb.box(-hw + 0.02, -hd + 0.75, h - 0.02, hw - 0.02, hd - 0.02, h + 0.05, material("fabric_grey"), bevel=0.03, segs=3)
        for sx in (-1, 1):
            mb.box(sx * 0.07, -hd + 0.14, h + 0.02, sx * (hw - 0.1), -hd + 0.56, h + 0.16, material("ceiling"), bevel=0.06, segs=4)
    elif k in ("bedside", "console"):
        leg = 0.12 if k == "console" else 0.1
        mb.box(-hw, -hd, leg, hw, hd - 0.02, h, M, bevel=0.003)
        fronts(-hw, hw, leg, h, hd - 0.02, max(1, round(w / 0.6)), M)
        for sx in (-1, 1):
            mb.box(sx * (hw - 0.06), -hd + 0.04, 0, sx * (hw - 0.03), hd - 0.06, leg, metal)
    elif k == "tv":
        mb.box(-hw, -hd, 0, hw, hd, h, dark, bevel=0.004)
    elif k == "rug":
        mb.box(-hw, -hd, 0, hw, hd, h, M)
    elif k == "bench":
        mb.box(-hw, -hd, 0.0, hw, hd, h - 0.08, material("oak_light"), bevel=0.004)
        mb.box(-hw, -hd, h - 0.08, hw, hd, h, M, bevel=0.03, segs=3)
    elif k == "slat_wall":
        mb.box(-hw, -hd, 0, hw, -hd + 0.008, h, material("wall_accent"))
        n = max(4, int(w / 0.06))
        step = w / n
        for i in range(n):
            x0 = -hw + step * i + step * 0.22
            mb.box(x0, -hd + 0.008, 0, x0 + step * 0.56, hd, h, M)
    elif k == "vanity":
        mb.box(-hw, -hd, 0.4, hw, hd - 0.02, h - 0.03, M)
        fronts(-hw, hw, 0.4, h - 0.03, hd - 0.02, 1, M)
        mb.box(-hw, -hd, h - 0.03, hw, hd + 0.01, h, top, bevel=0.003)
        mb.cyl(0, 0.02, h, h + 0.12, min(hw, hd) * 0.7, material("ceramic"), r2=min(hw, hd) * 0.78)
        mb.cyl(0, -hd + 0.07, h, h + 0.22, 0.012, steel)
        mb.box(-0.011, -hd + 0.07, h + 0.2, 0.011, -hd + 0.2, h + 0.222, steel)
    elif k == "mirror":
        mb.cyl(0, h / 2, -hd, hd, min(hw, h / 2), M, axis="Y", segs=48)
    elif k == "bathtub":
        c, t = material("ceramic"), 0.06
        mb.box(-hw, -hd, 0, hw, hd, 0.12, c)
        mb.box(-hw, -hd, 0.12, -hw + t, hd, h, c, bevel=0.012)
        mb.box(hw - t, -hd, 0.12, hw, hd, h, c, bevel=0.012)
        mb.box(-hw + t, -hd, 0.12, hw - t, -hd + t, h, c, bevel=0.012)
        mb.box(-hw + t, hd - t, 0.12, hw - t, hd, h, c, bevel=0.012)
        mb.cyl(-hw + 0.03, hd - 0.1, h, h + 0.16, 0.014, steel)
    elif k == "toilet":
        c = material("ceramic")
        mb.box(-hw, -hd + 0.02, 0.1, hw, hd, h, c, bevel=0.07, segs=4)
        mb.box(-hw + 0.01, -hd + 0.05, h, hw - 0.01, hd - 0.01, h + 0.03, c, bevel=0.012)
        mb.box(-0.12, -hd, 0.95, 0.12, -hd + 0.012, 1.12, steel, bevel=0.004)
    elif k == "plant":
        r = min(hw, hd)
        rng = _rng(it)
        mb.cyl(0, 0, 0, 0.38, r * 0.62, material("wall_accent"), r2=r * 0.74)
        mb.cyl(0, 0, 0.38, h * 0.62, 0.018, material("walnut"), segs=8)
        g = material(it.get("material") or "plant")
        for _ in range(16):
            a, rr = rng.uniform(0, math.tau), rng.uniform(0.0, r * 0.75)
            mb.sphere((rr * math.cos(a), rr * math.sin(a), rng.uniform(h * 0.55, h * 0.95)), rng.uniform(r * 0.34, r * 0.56), g,
                      sub=2, squash=rng.uniform(0.55, 0.9))
    elif k == "curtain":
        # штора раздвинута: два собранных полотна по краям окна
        part = w * float(P.get("gathered", 0.2))
        idx = mb.mi(M)
        for x_from in (-hw, hw - part):
            n = max(10, int(part / 0.03))
            vs = []
            for i in range(n + 1):
                x = x_from + part * i / n
                y = math.sin(i * math.pi / 2.5) * hd * 0.6
                vs.append((mb.bm.verts.new((x, y, 0.02)), mb.bm.verts.new((x, y, h))))
            for (a0, a1), (b0, b1) in zip(vs, vs[1:]):
                f = mb.bm.faces.new((a0, b0, b1, a1))
                f.material_index = idx
                f.smooth = True
        mb.box(-hw, -0.012, h, hw, 0.012, h + 0.03, metal)
    elif k == "ac_unit":
        mb.box(-hw, -hd, 0, hw, hd, h, M, bevel=0.03, segs=3)
        mb.box(-hw + 0.05, hd - 0.004, 0.03, hw - 0.05, hd + 0.002, 0.07, metal)
    else:
        mb.box(-hw, -hd, 0, hw, hd, h, M, bevel=0.004)
    ob = mb.finish(f"item_{it['id']}", "furniture")
    ob.location = (it["at"][0], it["at"][1], it.get("z", 0.0))
    ob.rotation_euler.z = math.radians(it.get("rot", 0.0))
    ob["kit_group"] = "furn"
    ob["kit_item"] = it["id"]
    ob["kit_kind"] = k
    return ob


# ---------------------------------------------------------------------------- свет
def _watts(lm, solid_angle=4 * math.pi):
    return lm * 4 * math.pi / (683.0 * solid_angle) * LIGHT_K


def _light(name, kind, loc, energy, cct, group_type, **kw):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = kelvin_rgb(cct)
    for k, v in kw.items():
        setattr(ld, k, v)
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    ob["kit_type"] = group_type
    ob["kit_base_w"] = energy
    return link(ob, "lights")


def build_lights():
    H = S["ceiling_h"]
    for g in S["lights"]:
        t, cct, z = g["type"], g["cct"], g["z"]
        rgb = kelvin_rgb(cct)
        glow = emission(f"emit_{g['id']}", rgb, 12.0)
        glow["kit_type"] = t
        mb = MB()
        if t == "spot":
            cone = math.radians(86)
            omega = 2 * math.pi * (1 - math.cos(cone / 2))
            for i, (x, y) in enumerate(g["points"]):
                _light(f"L_{g['id']}_{i + 1:02d}", "SPOT", (x, y, z - 0.03), _watts(g["lm"], omega), cct, t,
                       spot_size=cone, spot_blend=0.55, shadow_soft_size=0.035)
                mb.cyl(x, y, z - 0.004, z + 0.0, 0.042, material("metal_steel"), segs=20)
                mb.cyl(x, y, z - 0.006, z - 0.004, 0.03, glow, segs=20)
        elif t == "pendant":
            for i, (x, y) in enumerate(g["points"]):
                _light(f"L_{g['id']}_{i + 1:02d}", "POINT", (x, y, z - 0.06), _watts(g["lm"]), cct, t, shadow_soft_size=0.07)
                mb.cyl(x, y, z + 0.16, H, 0.004, material("metal_dark"), segs=8)
                mb.cyl(x, y, z, z + 0.16, 0.16, material("metal_dark"), r2=0.05, segs=32)
                mb.sphere((x, y, z + 0.0), 0.05, glow, sub=2)
        elif t == "sconce":
            for i, (x, y) in enumerate(g["points"]):
                room = _room_at((x, y))
                cx, cy = room["center"] if room else (x, y)
                d = Vector((cx - x, cy - y))
                d = d.normalized() if d.length > 1e-6 else Vector((1, 0))
                if abs(d.x) > abs(d.y):
                    d = Vector((math.copysign(1, d.x), 0))
                else:
                    d = Vector((0, math.copysign(1, d.y)))
                px, py = x + d.x * 0.09, y + d.y * 0.09
                _light(f"L_{g['id']}_{i + 1:02d}", "POINT", (px, py, z), _watts(g["lm"]), cct, t, shadow_soft_size=0.05)
                mb.sphere((px, py, z), 0.055, glow, sub=2)
                mb.box(min(x, px) - 0.01, min(y, py) - 0.01, z - 0.01, max(x, px) + 0.01, max(y, py) + 0.01, z + 0.01,
                       material("metal_dark"))
        else:
            pts = g["path"]
            for i, (a, b) in enumerate(zip(pts, pts[1:])):
                a, b = Vector(a), Vector(b)
                L = (b - a).length
                mid = (a + b) / 2
                ang = math.atan2(b.y - a.y, b.x - a.x)
                lm = g["lm_per_m"] * L
                ob = _light(f"L_{g['id']}_{i + 1:02d}", "AREA", (mid.x, mid.y, z - 0.012), _watts(lm, 2 * math.pi) * 0.5, cct, t,
                            shape="RECTANGLE", size=L, size_y=0.02)
                ob.rotation_euler.z = ang
                if t == "washer":
                    wall = _nearest_slats(mid)
                    if wall is not None:
                        side = 1.0 if (wall - mid).dot(Vector((-math.sin(ang), math.cos(ang)))) > 0 else -1.0
                        ob.rotation_euler.x = math.radians(-24.0 * side)
                    try:
                        ob.data.spread = math.radians(120)
                    except Exception:
                        pass
                u = (b - a) / L
                n = Vector((-u.y, u.x))
                vs = [mb.bm.verts.new((p.x, p.y, z - 0.003)) for p in (a + n * 0.012, a - n * 0.012, b - n * 0.012, b + n * 0.012)]
                mb.bm.faces.new(vs).material_index = mb.mi(glow)
        fx = mb.finish(f"fixtures_{g['id']}", "lights_mesh")
        fx["kit_group"] = "unlit"
        fx["kit_light_type"] = t
    sun = bpy.data.lights.new("SUN", "SUN")
    sun.energy = SUN_W
    sun.angle = math.radians(1.2)
    sun.color = (1.0, 0.93, 0.82)
    so = bpy.data.objects.new("SUN", sun)
    so.rotation_euler = (math.radians(58), 0.0, math.radians(S.get("sun_azimuth", 200)))
    so["kit_type"] = "sun"
    so["kit_base_w"] = sun.energy
    link(so, "lights")


def _nearest_slats(p):
    best = None
    for it in S["items"]:
        if it["kind"] != "slat_wall":
            continue
        c = Vector(it["at"])
        if best is None or (c - p).length < (best - p).length:
            best = c
    return best


# ---------------------------------------------------------------------------- камеры и режимы
def build_cameras():
    for c in S["cameras"]:
        cd = bpy.data.cameras.new(c["id"])
        cd.sensor_fit = "HORIZONTAL"
        cd.sensor_width = 36.0
        cd.lens = 18.0 / math.tan(math.radians(c["fov"]) / 2)
        cd.clip_start = 0.05
        cd.clip_end = 200
        ob = bpy.data.objects.new(c["id"], cd)
        eye, tgt = Vector(c["eye"]), Vector(c["target"])
        ob.location = eye
        d = tgt - eye
        flat = Vector((d.x, d.y, 0))
        ob.rotation_euler = flat.to_track_quat("-Z", "Y").to_euler()
        if flat.length > 1e-3:      # вертикали остаются вертикальными: наклон заменяем сдвигом объектива
            cd.shift_y = max(-0.35, min(0.35, (d.z / flat.length) * (cd.lens / cd.sensor_width)))
        ob["kit_mode"] = c["mode"]
        ob["kit_title"] = c["title"]
        link(ob, "cameras")


def build_world():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("World")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    sky = nt.nodes.new("ShaderNodeTexSky")
    for kind in ("MULTIPLE_SCATTERING", "NISHITA", "HOSEK_WILKIE"):
        try:
            sky.sky_type = kind
            break
        except Exception:
            continue
    for attr, val in (("sun_disc", False), ("sun_elevation", math.radians(32)), ("sun_rotation", math.radians(20))):
        try:
            setattr(sky, attr, val)
        except Exception:
            pass
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.name = "KIT_BG"
    ground = nt.nodes.new("ShaderNodeBackground")        # ниже горизонта — светлая «земля», а не чёрная пустота
    ground.name = "KIT_GROUND"
    ground.inputs["Color"].default_value = (0.42, 0.44, 0.46, 1.0)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = 0.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs[0], bg.inputs[0])
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], gt.inputs[0])
    nt.links.new(gt.outputs[0], mix.inputs[0])
    nt.links.new(ground.outputs[0], mix.inputs[1])
    nt.links.new(bg.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    w["kit_sky_base"] = SKY_BASE


def apply_mode(mode):
    md = dict(MODES[mode])
    if os.environ.get(f"KIT_EXP_{mode.upper()}"):
        md["exposure"] = float(os.environ[f"KIT_EXP_{mode.upper()}"])
    if os.environ.get(f"KIT_SPOT_{mode.upper()}"):
        md["spot"] = float(os.environ[f"KIT_SPOT_{mode.upper()}"])
    sc = bpy.context.scene
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and "kit_type" in ob:
            level = md.get(ob["kit_type"], 1.0)
            ob.data.energy = ob["kit_base_w"] * level
            ob.hide_render = level <= 0
    for m in bpy.data.materials:
        if m.get("kit_emit"):
            p = next(n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
            p.inputs["Emission Strength"].default_value = m["kit_emit_base"] * max(0.15, md.get(m.get("kit_type", "spot"), 1.0))
    w = sc.world
    w.node_tree.nodes.get("KIT_BG").inputs["Strength"].default_value = w["kit_sky_base"] * md["sky"]
    w.node_tree.nodes.get("KIT_GROUND").inputs["Strength"].default_value = w["kit_sky_base"] * md["sky"] * 6.0
    vs = sc.view_settings
    vs.exposure = md["exposure"]
    try:
        vs.use_white_balance = True
        vs.white_balance_temperature = md["wb"]
        vs.white_balance_tint = 10.0
    except Exception:
        pass
    return md


def setup_cycles(samples=64, res=(1280, 800)):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    for attr in dir(sc.render):       # Blender пишет в метаданные картинки путь к файлу сцены: отключаем
        if attr.startswith("use_stamp"):
            try:
                setattr(sc.render, attr, False)
            except Exception:
                pass
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = kind
            except Exception:
                continue
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == kind]
            if devs:
                for d in prefs.devices:
                    d.use = d.type == kind
                sc.cycles.device = "GPU"
                return kind
    except Exception:
        pass
    sc.cycles.device = "CPU"
    return "CPU"


def build_all(scene_json):
    load(scene_json)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()
    build_arch()
    build_openings()
    for it in S["items"]:
        build_item(it)
    build_lights()
    build_cameras()
    build_world()
    bpy.context.scene["kit_scene"] = json.dumps({"name": S["meta"].get("name", ""), "release": S["meta"].get("release", "")},
                                               ensure_ascii=False)
    return S
