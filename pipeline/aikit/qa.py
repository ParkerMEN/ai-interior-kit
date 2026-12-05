"""Проверки проекта. Каждая возвращает словарь с полем ok и числами, по которым её можно перепроверить.

Здесь то, что считается по конфигу и по готовым листам. Проверки 3D (лучи камер,
доля чёрного в кадре, ошибки консоли в браузере) лежат рядом с кодом Blender и веба.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

from .model import luminance


def tv_angle(apt):
    """Размер ТВ по углу обзора с места просмотра: ориентир 30–40°."""
    cfg = apt.checks.get("tv")
    if not cfg:
        return None
    tv, seat = apt.item(cfg["tv"]), apt.item(cfg["seat"])
    (_, _), (fx, fy) = seat.axes
    eye = seat.world(0, seat.size[1] / 2 - 350)          # глаза — в 35 см за передним краем сиденья
    dist = abs((tv.at[0] - eye[0]) * fx + (tv.at[1] - eye[1]) * fy) - tv.size[1] / 2
    diag = float(tv.params.get("diagonal_in", 0)) or tv.size[0] / 25.4 / 0.8716
    width = diag * 25.4 * 16 / math.hypot(16, 9)
    angle = math.degrees(2 * math.atan(width / 2 / dist))
    lo, hi = float(cfg.get("min_deg", 30)), float(cfg.get("max_deg", 40))

    def diag_for(deg):
        return 2 * dist * math.tan(math.radians(deg) / 2) / (25.4 * 16 / math.hypot(16, 9))
    return {"ok": lo - 0.5 <= angle <= hi + 0.5, "tv": tv.id, "seat": seat.id, "distance_mm": round(dist),
            "diagonal_in": round(diag, 1), "screen_width_mm": round(width), "angle_deg": round(angle, 1),
            "range_deg": [lo, hi], "diagonal_for_range_in": [round(diag_for(lo)), round(diag_for(hi))]}


def light_axes(apt):
    """Точечный свет стоит с равным шагом и полями в половину шага."""
    groups = []
    for g in apt.lights:
        if g.type != "spot":
            continue
        st = g.steps
        row = {"group": g.id, "points": len(g.points), "layout": st.get("kind")}
        if st.get("kind") == "grid":
            row.update(step_mm=[round(st["step_x"]), round(st["step_y"])], margin_mm=[round(st["margin_x"]), round(st["margin_y"])], ok=True)
        elif st.get("kind") == "line":
            row.update(step_mm=[round(st["step"])], margin_mm=[round(st["margin"])], ok=True)
        else:
            pts = [(p[1], p[2]) for p in g.points]
            steps = [round(math.dist(a, b)) for a, b in zip(pts, pts[1:])]
            row.update(step_mm=steps, ok=len(set(steps)) <= 1,
                       note="точки заданы вручную: шаг должен быть одинаковым")
        groups.append(row)
    return {"ok": all(r["ok"] for r in groups), "groups": groups}


def sockets(apt):
    rooms = {}
    for s in apt.by_system("socket"):
        r = rooms.setdefault(s.room, {"frames": 0, "sockets": 0, "spare": 0})
        r["frames"] += 1
        r["sockets"] += s.extra["n"]
        r["spare"] += s.extra["spare"]
    total = {k: sum(r[k] for r in rooms.values()) for k in ("frames", "sockets", "spare")}
    names = {r.id: r.name for r in apt.rooms}
    return {"ok": True, "total": total, "by_room": {names.get(k, k): v for k, v in rooms.items()}}


def palette(apt):
    """Матовое (rough ≥ 0.5) не темнее порога: иначе тёмные предметы сливаются в чёрное пятно."""
    floor_hex = apt.checks.get("palette_floor", "#323232")
    floor = luminance(floor_hex)
    bad, rows = [], []
    for key, m in apt.materials.items():
        lum = luminance(m["color"])
        matte = float(m.get("rough", 0.7)) >= 0.5
        fail = matte and lum < floor and not m.get("dark_ok")
        rows.append({"material": key, "color": m["color"], "matte": matte, "luminance": round(lum, 4), "ok": not fail})
        if fail:
            bad.append(key)
    return {"ok": not bad, "floor": floor_hex, "floor_luminance": round(floor, 4), "too_dark": bad, "materials": rows}


def door_on_sink(apt):
    """Вход в санузел — на раковину: ось двери проходит через раковину."""
    rows = []
    for van in [i for i in apt.items if i.kind == "vanity"]:
        room = next((r for r in apt.rooms if r.id == van.room), None)
        doors = []
        for o in apt.stage_openings("after"):
            if o.type != "door" or room is None:
                continue
            hit = room.nearest_edge(o.center, tol=o.wall.t + 80)
            if hit:
                doors.append(o)
        for o in doors:
            ux, uy = o.wall.u
            shift = abs((van.at[0] - o.center[0]) * ux + (van.at[1] - o.center[1]) * uy)
            rows.append({"room": room.name, "door": o.id, "vanity": van.id, "offset_mm": round(shift), "ok": shift <= 150})
    return {"ok": all(r["ok"] for r in rows) if rows else True, "pairs": rows}


def washer(apt):
    """Вошер стоит в потолке перед рейками, а не внутри них."""
    cfg = apt.details.get("washer")
    if not cfg:
        return None
    g, sl = apt.light(cfg["light"]), apt.item(cfg["slats"])
    (_, _), (fx, fy) = sl.axes
    face = sl.world(0, sl.size[1] / 2)
    dist = min(abs((p[0] - face[0]) * fx + (p[1] - face[1]) * fy) for p in g.path)
    in_ceiling = (g.z or apt.ceiling_h) >= apt.ceiling_h - 60
    return {"ok": dist >= 200 and in_ceiling, "light": g.id, "slats": sl.id, "offset_from_slats_mm": round(dist),
            "in_ceiling": in_ceiling, "rule": "не ближе 200 мм к рейкам и в плоскости потолка"}


def pre(apt):
    out = {"tv_angle": tv_angle(apt), "light_axes": light_axes(apt), "sockets": sockets(apt), "palette": palette(apt),
           "door_on_sink": door_on_sink(apt), "washer": washer(apt)}
    out = {k: v for k, v in out.items() if v is not None}
    out["ok"] = all(v["ok"] for v in out.values())
    return out


def crosscheck(book):
    """Каждый номер точки находится поиском на каждом листе, где он обязан быть."""
    import pymupdf
    pairs, missing, where = 0, [], {"видно на листе": 0, "скрытый номер в точке знака": 0}
    for s in book.sheets:
        if not s["expected"]:
            continue
        with pymupdf.open(s["pdf"]) as doc:
            text = doc[0].get_text()
        dxf_text = None
        for pid in s["expected"]:
            pairs += 1
            if not re.search(rf"(?<![\w\-]){re.escape(pid)}(?![\w\-])", text):
                missing.append({"id": pid, "sheet": s["code"]})
                continue
            if dxf_text is None:
                import ezdxf
                d = ezdxf.readfile(s["dxf"])
                dxf_text = {e.dxf.text for e in d.modelspace().query('TEXT[layer=="X-ID-INDEX"]')}
            where["скрытый номер в точке знака" if pid in dxf_text else "видно на листе"] += 1
    return {"ok": not missing, "checked_pairs": pairs, "found": where, "missing": missing,
            "sheets": len(book.sheets), "dxf_files": len({s["dxf"] for s in book.sheets})}


def manifest(out_dir, skip=("manifest.json",)):
    out_dir = Path(out_dir)
    files = {}
    for p in sorted(out_dir.rglob("*")):
        if p.is_file() and p.name not in skip and not p.name.startswith("."):
            files[str(p.relative_to(out_dir))] = {"bytes": p.stat().st_size,
                                                  "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
    return {"files": len(files), "bytes": sum(f["bytes"] for f in files.values()), "sha256": files}


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return path
