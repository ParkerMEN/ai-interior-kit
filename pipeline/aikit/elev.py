"""Развёртки стен: строятся сами из плана.

Для каждой стороны помещения рисуется стена «как видит человек изнутри»: проёмы,
мебель у стены и все точки с номером и высотой. Отдельно рисовать развёртки не нужно.
"""
from __future__ import annotations

from ezdxf.enums import TextEntityAlignment as TA

from .plans import sym_light, sym_socket, sym_switch, sym_water
from .sheet import BLUE, GREY, INK, OCHRE, PURPLE, TEAL, WATER

ROW_W = 386.0
TOP = 256.0
GAP = 16.0


def _pack(lengths, scale):
    rows, cur, used = [], [], 0.0
    for i, L in enumerate(lengths):
        w = L / scale
        if cur and used + w + GAP > ROW_W:
            rows.append(cur)
            cur, used = [], 0.0
        cur.append(i)
        used += w + GAP
    if cur:
        rows.append(cur)
    return rows


def _layout(room, H):
    lengths = [e.length for e in room.edges]
    for scale in (20.0, 25.0, 40.0, 50.0, 75.0, 100.0):
        rows = _pack(lengths, scale)
        if len(rows) * (H / scale + 26.0) <= 196.0 and max(lengths) / scale <= ROW_W:
            return scale, rows
    return 100.0, _pack(lengths, 100.0)


def _items_on(apt, edge):
    out = []
    for it in apt.items:
        if it.room != edge.room.id or it.kind == "rug":
            continue
        loc = [edge.locate(p) for p in it.footprint]
        s0, s1 = min(v[0] for v in loc), max(v[0] for v in loc)
        if min(v[1] for v in loc) > 130 or max(v[1] for v in loc) <= 0:
            continue
        s0, s1 = max(0.0, s0), min(edge.length, s1)
        if s1 - s0 > 20:
            out.append((it, s0, s1))
    return out


def _draw_item(sh, O, it, s0, s1):
    z0, z1 = it.z, it.z + it.size[2]
    col = (120, 126, 130)

    def R(a, b, c, d, rgb=col, lw=None):
        sh.m_pline([(O[0] + a, O[1] + b), (O[0] + c, O[1] + b), (O[0] + c, O[1] + d), (O[0] + a, O[1] + d)], rgb, "I-FURN",
                   close=True, lw=lw)

    def V(x, a, b):
        sh.m_pline([(O[0] + x, O[1] + a), (O[0] + x, O[1] + b)], (170, 174, 178), "I-FURN-THIN")

    if it.kind == "tv":
        sh.m_fill([(O[0] + s0, O[1] + z0), (O[0] + s1, O[1] + z0), (O[0] + s1, O[1] + z1), (O[0] + s0, O[1] + z1)], (70, 74, 78))
    R(s0, z0, s1, z1)
    if it.kind in ("kitchen_base", "kitchen_upper", "kitchen_tall", "wardrobe", "console"):
        n = max(1, round((s1 - s0) / 600))
        for i in range(1, n):
            V(s0 + (s1 - s0) * i / n, z0, z1)
        if it.kind == "kitchen_base":
            sh.m_pline([(O[0] + s0, O[1] + z1 - 40), (O[0] + s1, O[1] + z1 - 40)], col, "I-FURN")
    elif it.kind in ("slat_wall", "curtain"):
        step = 60.0 if it.kind == "slat_wall" else 150.0
        x = s0 + step
        while x < s1:
            V(x, z0, z1)
            x += step
    if (s1 - s0) / sh.scale > 9 and (z1 - z0) / sh.scale > 4:
        sh.m_text(it.id, (O[0] + (s0 + s1) / 2, O[1] + (z0 + z1) / 2), 1.5, GREY, TA.MIDDLE_CENTER)


def _draw_edge(sh, apt, edge, O, H):
    L = edge.length
    s = sh.scale
    sh.m_pline([(O[0], O[1]), (O[0] + L, O[1]), (O[0] + L, O[1] + H), (O[0], O[1] + H)], INK, "A-WALL", close=True, lw=35)
    sh.m_pline([(O[0] - 3 * s, O[1]), (O[0] + L + 3 * s, O[1])], INK, "A-WALL", lw=50)
    for o in apt.stage_openings("after"):
        so, d = edge.locate(o.center)
        if not (-(o.wall.t + 60) <= d <= 60 and -1 <= so <= L + 1):
            continue
        a, b = max(0.0, so - o.width / 2), min(L, so + o.width / 2)
        z0, z1 = o.sill, o.sill + o.height
        col = BLUE if o.type == "window" else INK
        sh.m_fill([(O[0] + a, O[1] + z0), (O[0] + b, O[1] + z0), (O[0] + b, O[1] + z1), (O[0] + a, O[1] + z1)], (244, 246, 247))
        sh.m_pline([(O[0] + a, O[1] + z0), (O[0] + b, O[1] + z0), (O[0] + b, O[1] + z1), (O[0] + a, O[1] + z1)], col,
                   "A-GLAZ" if o.type == "window" else "A-DOOR", close=True, lw=25)
        if o.type == "window":
            sh.m_pline([(O[0] + (a + b) / 2, O[1] + z0), (O[0] + (a + b) / 2, O[1] + z1)], col, "A-GLAZ")
        sh.m_text(o.id, (O[0] + (a + b) / 2, O[1] + (z0 + z1) / 2), 1.7, col, TA.MIDDLE_CENTER)
    for it, s0, s1 in sorted(_items_on(apt, edge), key=lambda v: -(v[2] - v[1])):
        _draw_item(sh, O, it, s0, s1)
    for pt in apt.points:
        if pt.room != edge.room.id:
            continue
        if pt.system == "light" and pt.extra.get("type") != "sconce":
            continue
        hit = edge.room.nearest_edge(pt.at)
        if not hit or hit[0].index != edge.index:
            continue
        c = (O[0] + hit[1], O[1] + pt.h)
        col = {"socket": BLUE, "switch": PURPLE, "water": WATER, "light": OCHRE}[pt.system]
        if pt.system == "socket":
            sym_socket(sh, c, pt.extra["n"])
        elif pt.system == "switch":
            sym_switch(sh, c)
        elif pt.system == "water":
            sym_water(sh, c)
        else:
            sym_light(sh, c, "sconce")
        sh.m_text(pt.id, (c[0], c[1] + 2.0 * s), 1.4, col, TA.BOTTOM_CENTER)
        sh.m_text(f"h {pt.h:.0f}", (c[0], c[1] - 2.0 * s), 1.2, GREY, TA.TOP_CENTER)
        sh.expect(pt.id, c)
    sh.dim((O[0], O[1]), (O[0] + L, O[1]), -5.0 * s)
    sh.dim((O[0], O[1]), (O[0], O[1] + H), 4.0 * s)
    sh.m_text(f"Стена {edge.letter}", (O[0], O[1] + H + 2.2 * s), 2.3, TEAL)


def _key_plan(sh, apt, room, x, y, k=200.0):
    x0, y0, _, _ = apt.bounds
    for r in apt.rooms:
        pts = [(x + (p[0] - x0) / k, y + (p[1] - y0) / k) for p in r.polygon]
        sh.pline(pts, rgb=INK if r.id == room.id else (190, 194, 198), close=True, lw=35 if r.id == room.id else 9,
                 layer="A-ANNO-TEXT")
    cx, cy = room.shape.representative_point().coords[0]
    for e in room.edges:
        mx, my = (e.a[0] + e.b[0]) / 2, (e.a[1] + e.b[1]) / 2
        px = x + (mx + (cx - mx) * 0.0 - x0) / k
        py = y + (my - y0) / k
        L = e.length
        nx, ny = -(e.b[1] - e.a[1]) / L, (e.b[0] - e.a[0]) / L
        sh.text(e.letter, px + nx * 3.2, py + ny * 3.2 - 1.0, 2.0, rgb=TEAL, align=TA.CENTER)
    sh.text("Где какая стена", x, y - 6.0, 1.8, rgb=GREY)


def sheets(book):
    apt = book.apt
    H = apt.ceiling_h
    out = []
    for room in apt.rooms:
        scale, rows = _layout(room, H)
        code = apt.elev_code(room.id)
        sh = book.sheet(code, f"Развёртки: {room.name.lower()}", scale=scale, status="РМ", section="РЗ", plan_at=(0.0, 0.0),
                        subtitle="Стены показаны изнутри помещения. У каждой точки — номер и высота от чистого пола.")
        edges = room.edges
        y = TOP - H / scale - 6.0
        for row in rows:
            x = 34.0
            for i in row:
                _draw_edge(sh, apt, edges[i], sh.P(x, y), H)
                x += edges[i].length / scale + GAP
            y -= H / scale + 26.0
        x0, y0, x1, y1 = apt.bounds
        _key_plan(sh, apt, room, 30.0, 22.0)
        out.append(sh.save())
    return out
