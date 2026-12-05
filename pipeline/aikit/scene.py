"""scene.json — одна сцена для Blender и для 3D-просмотра в браузере.

Всё в метрах, X и Y как на плане, Z вверх. Blender и браузер геометрию не придумывают:
они читают этот файл, а он собран из apartment.yaml.
"""
from __future__ import annotations

SEAT_H = {"sofa": 0.42, "chair": 0.46, "bed": 0.48, "bench": 0.45}
EYE_ABOVE_SEAT = 0.74


def m(v):
    return round(float(v) / 1000.0, 4)


def build(apt):
    walls = [{"id": w.id, "a": [m(w.a[0]), m(w.a[1])], "b": [m(w.b[0]), m(w.b[1])], "t": m(w.t), "kind": w.kind,
              "state": w.state} for w in apt.stage_walls("after")]
    openings = []
    for o in apt.stage_openings("after"):
        c = o.center
        openings.append({
            "id": o.id, "type": o.type, "name": o.name, "wall": o.wall.id, "center": [m(c[0]), m(c[1])],
            "u": [round(v, 6) for v in o.wall.u], "width": m(o.width), "height": m(o.height), "sill": m(o.sill),
            "t": m(o.wall.t), "hinge": [m(v) for v in o.hinge_point], "latch": [m(v) for v in o.latch_point],
            "open_dir": [round(v, 6) for v in o.open_dir]})
    items, seats = [], []
    for it in apt.items:
        items.append({"id": it.id, "kind": it.kind, "name": it.name, "room": it.room, "at": [m(it.at[0]), m(it.at[1])],
                      "size": [m(v) for v in it.size], "z": m(it.z), "rot": round(it.facing - 90.0, 3),
                      "material": it.material, "top": it.top, "params": it.params})
        if it.seat:
            (_, _), (fx, fy) = it.axes
            sh = SEAT_H.get(it.kind, 0.45)
            back = it.size[1] * (0.12 if it.kind in ("sofa", "chair") else 0.0)
            px, py = it.world(0, back)
            seats.append({"id": it.id, "name": it.name, "pos": [m(px), m(py), round(sh + EYE_ABOVE_SEAT, 3)],
                          "look": [round(fx, 4), round(fy, 4)]})
    lights = []
    for g in apt.lights:
        z = m(g.z if g.z is not None else apt.ceiling_h)
        lights.append({"id": g.id, "type": g.type, "room": g.room, "name": g.name, "lm": g.lm, "lm_per_m": g.lm_per_m,
                       "cct": g.cct, "z": z, "points": [[m(x), m(y)] for _, x, y in g.points],
                       "path": [[m(x), m(y)] for x, y in g.path]})
    shape = apt.wall_shape("after")
    collide = []
    for g in getattr(shape, "geoms", [shape]):
        for ring in [g.exterior] + list(g.interiors):
            pts = list(ring.coords)
            collide += [[m(a[0]), m(a[1]), m(b[0]), m(b[1])] for a, b in zip(pts, pts[1:])]
    solids = []
    for it in apt.items:
        if it.kind in ("rug", "curtain", "kitchen_upper", "ac_unit", "mirror", "tv", "slat_wall") or it.z > 900:
            continue
        fp = it.footprint
        solids.append({"id": it.id, "poly": [[m(x), m(y)] for x, y in fp]})
    x0, y0, x1, y1 = apt.bounds
    return {
        "meta": {k: apt.meta.get(k, "") for k in ("name", "code", "release", "date", "basis")},
        "ceiling_h": m(apt.ceiling_h),
        "bounds": [m(x0), m(y0), m(x1), m(y1)],
        "materials": apt.materials,
        "rooms": [{"id": r.id, "name": r.name, "polygon": [[m(x), m(y)] for x, y in r.polygon], "floor": r.floor,
                   "walls": r.walls, "center": [m(v) for v in r.shape.representative_point().coords[0]]} for r in apt.rooms],
        "walls": walls, "openings": openings, "items": items, "lights": lights, "seats": seats,
        "cameras": [{"id": c.id, "title": c.title, "eye": [m(v) for v in c.eye], "target": [m(v) for v in c.target],
                     "fov": c.fov, "mode": c.mode} for c in apt.cameras],
        "collide": {"walls": collide, "solids": solids},
    }
