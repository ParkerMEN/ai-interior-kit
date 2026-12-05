"""Планы: основа со стенами и проёмами, условные знаки мебели и точек, листы АР, ЭЛ и ВК."""
from __future__ import annotations

import math

from ezdxf.enums import TextEntityAlignment as TA
from shapely.ops import unary_union

from .model import hex_rgb
from .sheet import BLUE, GREY, INK, LIGHT, OCHRE, PURPLE, RED, TEAL, WATER, arc_points

TX = 216.0                   # левый край колонки с таблицами
PLAN_BOX = (186.0, 140.0)    # сколько бумаги отдаём плану: ширина и высота, мм
WALL_FILL = (150, 156, 160)
NEW_FILL = (170, 214, 208)
TYPE_TITLE = {"spot": "точечный", "pendant": "подвес", "led": "лента", "washer": "вошер", "sconce": "бра"}


def tint(hex_color, k=0.55):
    r, g, b = hex_rgb(hex_color)
    return tuple(int(c + (255 - c) * k) for c in (r, g, b))


# ---------------------------------------------------------------------------- лист плана
def plan_sheet(book, code, title, **kw):
    """Лист с планом: масштаб подбирается под квартиру, план прижат к левому верхнему углу,
    под ним остаётся место для условных обозначений и примечаний."""
    x0, y0, x1, y1 = book.apt.bounds
    need_w, need_h = (x1 - x0) + 1500.0, (y1 - y0) + 1500.0
    scale = next((sc for sc in (20.0, 25.0, 40.0, 50.0, 75.0, 100.0, 200.0)
                  if need_w / sc <= PLAN_BOX[0] and need_h / sc <= PLAN_BOX[1]), 200.0)
    plan_at = (28.0 - (x0 - 450.0) / scale, 257.0 - (y1 + 450.0) / scale)
    sh = book.sheet(code, title, scale=scale, plan_at=plan_at, **kw)
    sh.note_y = plan_at[1] + (y0 - 1250.0) / scale - 6.0
    return sh


def notes(sh, text, x=112.0, width=58):
    sh.text("Примечания", x, sh.note_y, 2.2, rgb=TEAL)
    sh.lines(text, x, sh.note_y - 5.0, width, 2.0, rgb=INK)


# ---------------------------------------------------------------------------- основа плана
def draw_walls(sh, apt, stage="after"):
    old = [w for w in apt.stage_walls(stage) if w.state == "existing"]
    new = [w for w in apt.stage_walls(stage) if w.state != "existing"]
    shape_old = apt.wall_shape(stage, old)
    sh.m_shape(shape_old, WALL_FILL, INK, "A-WALL", lw=35)
    if new:
        shape_new = apt.wall_shape(stage, new).difference(shape_old.buffer(0.5))
        sh.m_shape(shape_new, NEW_FILL, TEAL, "A-WALL-NEW", lw=35)


def draw_openings(sh, apt, stage="after"):
    for o in apt.stage_openings(stage):
        w = o.wall
        h = w.t / 2
        if o.type == "window":
            sh.m_pline([w.at(o.s0, -h), w.at(o.s1, -h), w.at(o.s1, h), w.at(o.s0, h)], BLUE, "A-GLAZ", close=True)
            for off in (-h / 3, h / 3):
                sh.m_pline([w.at(o.s0, off), w.at(o.s1, off)], BLUE, "A-GLAZ")
            continue
        for s in (o.s0, o.s1):
            sh.m_pline([w.at(s, -h), w.at(s, h)], INK, "A-DOOR")
        if o.type == "portal":
            for off in (-h, h):
                sh.m_pline([w.at(o.s0, off), w.at(o.s1, off)], GREY, "A-DOOR", lt="DASHED2")
            continue
        hx, hy = o.hinge_point
        dx, dy = o.open_dir
        lx, ly = o.latch_point
        cx, cy = (lx - hx) / o.width, (ly - hy) / o.width
        fx, fy = hx + dx * h, hy + dy * h
        sh.m_pline([(fx, fy), (fx + dx * o.width, fy + dy * o.width)], INK, "A-DOOR", lw=35)
        arc = [(fx + (cx * math.cos(a) + dx * math.sin(a)) * o.width, fy + (cy * math.cos(a) + dy * math.sin(a)) * o.width)
               for a in (math.radians(i * 90 / 14) for i in range(15))]
        sh.m_pline(arc, GREY, "A-DOOR")


def draw_room_labels(sh, apt, areas=True, h=2.4):
    for r in apt.rooms:
        c = r.shape.representative_point()
        labels = r.labels or [{"text": r.name, "at": (c.x, c.y)}]
        for i, lb in enumerate(labels):
            sh.m_text(lb["text"], tuple(lb["at"]), h, TEAL, TA.MIDDLE_CENTER)
        if areas:
            at = labels[0]["at"]
            txt = f"{r.name} · {r.area_m2:.1f} м²" if r.labels else f"{r.area_m2:.1f} м²"
            sh.m_text(txt, (at[0], at[1] - 4.2 * sh.scale), 1.9, GREY, TA.MIDDLE_CENTER)


# ---------------------------------------------------------------------------- мебель на плане
def draw_item(sh, it, ghost=False, label=None):
    w, d = it.size[0] / 2, it.size[1] / 2
    rgb = LIGHT if ghost else (70, 78, 84)
    thin = (200, 204, 206) if ghost else (140, 146, 150)

    def box(x0, y0, x1, y1, col=rgb, lt=None, layer="I-FURN"):
        sh.m_pline(it.local_rect(x0, y0, x1, y1), col, layer, close=True, lt=lt)

    def line(x0, y0, x1, y1, col=thin):
        sh.m_pline([it.world(x0, y0), it.world(x1, y1)], col, "I-FURN-THIN")

    def circle(x, y, r, col=thin):
        sh.m_circle(it.world(x, y), r, col, layer="I-FURN-THIN")

    k = it.kind
    if k in ("rug",):
        box(-w, -d, w, d, thin, lt="DASHED2", layer="I-FURN-THIN")
    elif k in ("kitchen_upper", "ac_unit"):
        box(-w, -d, w, d, thin, lt="DASHED2", layer="I-FURN-THIN")
        if k == "ac_unit":
            sh.m_text("AC", it.at, 1.6, thin, TA.MIDDLE_CENTER)
    elif k == "curtain":
        n = max(6, int(it.size[0] / 150))
        pts = [it.world(-w + 2 * w * i / n, (d * 0.7 if i % 2 else -d * 0.7)) for i in range(n + 1)]
        sh.m_pline(pts, thin, "I-FURN-THIN")
    elif k == "slat_wall":
        box(-w, -d, w, d)
        n = max(8, int(it.size[0] / 60))
        for i in range(1, n):
            x = -w + 2 * w * i / n
            line(x, -d, x, d)
    elif k in ("tv", "mirror"):
        sh.m_pline([it.world(-w, 0), it.world(w, 0)], rgb, "I-FURN", lw=50)
    elif k == "plant":
        r = min(w, d)
        circle(0, 0, r, rgb)
        for a in range(0, 360, 45):
            line(0, 0, r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))
    else:
        box(-w, -d, w, d)
        if k == "sofa":
            line(-w, -d + 0.24 * 2 * d, w, -d + 0.24 * 2 * d)
            for x in (-w + 0.09 * 2 * w, w - 0.09 * 2 * w):
                line(x, -d + 0.24 * 2 * d, x, d)
            line(0, -d + 0.24 * 2 * d, 0, d)
        elif k == "bed":
            line(-w, -d + 80, w, -d + 80)
            for x0 in (-w + 80, 40):
                box(x0, -d + 140, x0 + w - 120, -d + 560, thin, layer="I-FURN-THIN")
            line(-w, -d + 700, w, -d + 700)
        elif k == "chair":
            line(-w, -d + 70, w, -d + 70)
        elif k in ("kitchen_tall", "wardrobe", "washer_column"):
            line(-w, -d, w, d)
            line(-w, d, w, -d)
        elif k == "kitchen_base":
            line(-w, d - 30, w, d - 30)
            sx = -w + float(it.params.get("sink", 0))
            hx = -w + float(it.params.get("hob", 0))
            if "sink" in it.params:
                box(sx - 250, -d + 90, sx + 250, d - 110, thin, layer="I-FURN-THIN")
                circle(sx, -d + 60, 22)
            if "hob" in it.params:
                box(hx - 290, -d + 60, hx + 290, d - 60, thin, layer="I-FURN-THIN")
                for cx_ in (-140, 140):
                    for cy_ in (-110, 110):
                        circle(hx + cx_, cy_, 75)
        elif k == "bathtub":
            pts = [it.world(*p) for p in ((-w + 70, -d + 120), (-w + 120, -d + 60), (w - 120, -d + 60), (w - 70, -d + 120),
                                          (w - 70, d - 120), (w - 120, d - 60), (-w + 120, d - 60), (-w + 70, d - 120))]
            sh.m_pline(pts, thin, "I-FURN-THIN", close=True)
            circle(-w + 230, 0, 28)
        elif k == "vanity":
            sh.m_pline([it.world(*p) for p in arc_points((0, 20), min(w, d) * 0.72, 0, 360, 20)], thin, "I-FURN-THIN", close=True)
            circle(0, -d + 70, 20)
        elif k == "toilet":
            sh.m_pline([it.world(0.80 * w * math.cos(a), 0.15 * d + 0.82 * d * math.sin(a))
                        for a in (math.radians(i * 18) for i in range(20))], thin, "I-FURN-THIN", close=True)
            line(-w, -d + 150, w, -d + 150)
    if label:
        at = it.world(0, 650) if it.size[1] < 150 else it.at
        sh.m_text(label, at, 1.9, (40, 46, 52) if not ghost else GREY, TA.MIDDLE_CENTER)


def draw_furniture(sh, apt, ghost=False, numbers=False):
    order = {"rug": 0, "curtain": 1}
    numbered = {}
    n = 0
    for it in sorted(apt.items, key=lambda i: order.get(i.kind, 2)):
        lab = None
        if numbers and it.kind not in ("rug", "curtain", "kitchen_upper"):
            n += 1
            numbered[it.id] = n
            lab = str(n)
        draw_item(sh, it, ghost, lab)
    return numbered


def plan_base(sh, apt, stage="after", furniture=None, labels=True, areas=True):
    """furniture: None | 'ghost' | 'full' | 'numbers'."""
    numbered = {}
    if furniture:
        numbered = draw_furniture(sh, apt, ghost=furniture == "ghost", numbers=furniture == "numbers")
    draw_walls(sh, apt, stage)
    draw_openings(sh, apt, stage)
    if labels:
        draw_room_labels(sh, apt, areas)
    return numbered


def outer_dims(sh, apt):
    x0, y0, x1, y1 = apt.bounds
    sh.dim((x0, y0), (x1, y0), -650)
    sh.dim((x1, y0), (x1, y1), -650)


# ---------------------------------------------------------------------------- знаки точек
def label_dir(apt, pt):
    """Куда вынести подпись: внутрь помещения от ближайшей стены."""
    room = next((r for r in apt.rooms if r.id == pt.room), None)
    hit = room.nearest_edge(pt.at) if room else None
    if not hit:
        return 0.0, 1.0
    e = hit[0]
    L = e.length
    ux, uy = (e.b[0] - e.a[0]) / L, (e.b[1] - e.a[1]) / L
    return -uy, ux


def put_label(sh, xy, direction, text, h=1.5, rgb=INK, gap=2.4):
    dx, dy = direction
    p = (xy[0] + dx * gap * sh.scale, xy[1] + dy * gap * sh.scale)
    if abs(dx) > abs(dy):
        sh.m_text(text, p, h, rgb, TA.MIDDLE_LEFT if dx > 0 else TA.MIDDLE_RIGHT)
    else:
        sh.m_text(text, p, h, rgb, TA.BOTTOM_CENTER if dy > 0 else TA.TOP_CENTER)


def sym_socket(sh, xy, n=1, rgb=BLUE):
    r = 1.3 * sh.scale
    sh.m_circle(xy, r, rgb, fill=(255, 255, 255), layer="X-PT-SOCK", lw=25)
    sh.m_pline([(xy[0] - r, xy[1]), (xy[0] + r, xy[1])], rgb, "X-PT-SOCK")
    if n > 1:
        sh.m_pline([(xy[0], xy[1] - r), (xy[0], xy[1] + r)], rgb, "X-PT-SOCK")


def sym_switch(sh, xy, rgb=PURPLE):
    r = 1.2 * sh.scale
    sh.m_fill([(xy[0] - r, xy[1] - r), (xy[0] + r, xy[1] - r), (xy[0] + r, xy[1] + r), (xy[0] - r, xy[1] + r)], (255, 255, 255))
    sh.m_pline([(xy[0] - r, xy[1] - r), (xy[0] + r, xy[1] - r), (xy[0] + r, xy[1] + r), (xy[0] - r, xy[1] + r)], rgb,
               "X-PT-CTRL", close=True, lw=25)
    sh.m_pline([(xy[0], xy[1] - r), (xy[0], xy[1] + r)], rgb, "X-PT-CTRL")


def sym_water(sh, xy, rgb=WATER):
    r = 1.5 * sh.scale
    pts = [(xy[0], xy[1] - r), (xy[0] + r, xy[1]), (xy[0], xy[1] + r), (xy[0] - r, xy[1])]
    sh.m_fill(pts, (255, 255, 255))
    sh.m_pline(pts, rgb, "X-PT-WATER", close=True, lw=25)


def sym_light(sh, xy, kind, rgb=OCHRE):
    s = sh.scale
    if kind == "pendant":
        sh.m_circle(xy, 2.0 * s, rgb, fill=(255, 255, 255), layer="X-PT-LIGHT", lw=25)
        sh.m_circle(xy, 0.5 * s, rgb, fill=rgb, layer="X-PT-LIGHT")
    elif kind == "sconce":
        pts = arc_points(xy, 1.5 * s, 0, 360, 16)
        sh.m_fill(pts, rgb)
    else:
        r = 1.2 * s
        sh.m_circle(xy, r, rgb, fill=(255, 255, 255), layer="X-PT-LIGHT", lw=25)
        k = r * 0.7
        sh.m_pline([(xy[0] - k, xy[1] - k), (xy[0] + k, xy[1] + k)], rgb, "X-PT-LIGHT")
        sh.m_pline([(xy[0] - k, xy[1] + k), (xy[0] + k, xy[1] - k)], rgb, "X-PT-LIGHT")


def legend(sh, x, y, items):
    """items: [(знак, подпись)]; знак: sock|sock2|switch|water|spot|pendant|sconce|led|washer|wall|new|fill|cut|axis."""
    for kind, text in items:
        c = sh.P(x + 2.5, y + 0.9)
        if kind == "sock":
            sym_socket(sh, c, 1)
        elif kind == "sock2":
            sym_socket(sh, c, 2)
        elif kind == "switch":
            sym_switch(sh, c)
        elif kind == "water":
            sym_water(sh, c)
        elif kind in ("spot", "pendant", "sconce"):
            sym_light(sh, c, kind)
        elif kind == "led":
            sh.pline([(x, y + 0.9), (x + 5, y + 0.9)], rgb=OCHRE, layer="X-PT-LIGHT", lw=50)
        elif kind == "washer":
            sh.pline([(x, y + 0.9), (x + 5, y + 0.9)], rgb=RED, layer="X-PT-LIGHT", lw=50, lt="DASHED2")
        elif kind == "axis":
            sh.pline([(x, y + 0.9), (x + 5, y + 0.9)], rgb=(150, 110, 60), layer="X-AXIS", lt="DASHDOT2")
        else:
            col = {"wall": WALL_FILL, "new": NEW_FILL, "fill": (236, 200, 150), "cut": (240, 170, 170)}[kind]
            sh.fill(x, y - 0.4, x + 5, y + 2.2, col)
            sh.rect(x, y - 0.4, x + 5, y + 2.2, rgb=INK)
        sh.text(text, x + 8, y, 2.0)
        y -= 5.2
    return y


# ---------------------------------------------------------------------------- листы АР
def sheet_measure(book):
    apt = book.apt
    sh = plan_sheet(book, "АР-01", "Обмерный план и что замерить", status="ПР", section="АР",
                    subtitle="Состояние «как сдал застройщик». Размеры — эскиз: каждое число подтверждается обмером.")
    plan_base(sh, apt, "before", furniture=None)
    outer_dims(sh, apt)
    for r in apt.rooms:
        x0, y0, x1, y1 = r.shape.bounds
        sh.dim((x0, y0 + 250), (x1, y0 + 250), 0, text=f"{x1 - x0:.0f}*")
        sh.dim((x0 + 250, y0), (x0 + 250, y1), 0, text=f"{y1 - y0:.0f}*")
    notes(sh, "Звёздочка — размер с плана, не из обмера. Замерщик вписывает факт рядом.\n"
              "Пока обмера нет, весь комплект остаётся эскизом: ворота G01.", x=26.0, width=96)
    rows = [[m["id"], m["what"], ""] for m in apt.measure]
    sh.table(TX, 262, [("№", 12, 6), ("Что замерить", 128, 66), ("Факт", 50, 22)], rows)
    return sh.save()


def sheet_demolition(book):
    apt = book.apt
    sh = plan_sheet(book, "АР-02", "План демонтажа", status="ЖД", section="АР",
                    subtitle="Красное — вырезать проём или разобрать стену. Работы начинают после ворот G01 и G02.")
    plan_base(sh, apt, "before", furniture=None, areas=False)
    rows = []
    for o in apt.openings:
        if o.state == "new" and o.wall.state == "existing":
            sh.m_shape(o.poly(), (240, 170, 170), RED, "A-WALL-DEMO", lw=35)
            c = o.center
            sh.m_text(o.id, (c[0] + 5 * sh.scale, c[1] + 3 * sh.scale), 2.0, RED)
            sh.expect(o.id)
            area = o.width * o.height / 1e6
            rows.append([o.id, o.name or "Новый проём", f"{o.width:.0f} × {o.height:.0f}", f"стена {o.wall.t:.0f}", f"{area:.2f}"])
    for w in apt.walls:
        if w.state == "demolish":
            sh.m_shape(w.rect(), (240, 170, 170), RED, "A-WALL-DEMO", lw=35)
            rows.append([w.id, "Разобрать стену", f"{w.length:.0f} × {apt.ceiling_h:.0f}", f"стена {w.t:.0f}",
                         f"{w.length * apt.ceiling_h / 1e6:.2f}"])
    legend(sh, 26, sh.note_y, [("wall", "существующая стена"), ("cut", "вырезать проём, разобрать")])
    notes(sh, "Перед резкой проверить, что перегородка не несущая и в ней нет трасс: ворота G02.\n"
              "Перемычку над новым проёмом назначает конструктор.")
    sh.table(TX, 262, [("№", 14, 8), ("Работа", 78, 42), ("Размер, мм", 40, 18), ("Где", 36, 16), ("м²", 22, 8)],
             rows or [["—", "Демонтажа нет", "", "", ""]])
    return sh.save()


def sheet_construction(book):
    apt = book.apt
    sh = plan_sheet(book, "АР-03", "План монтажа перегородок", status="ЖД", section="АР",
                    subtitle="Зелёное — новая перегородка, оранжевое — заложить проём. Привязки — от существующих стен.")
    plan_base(sh, apt, "after", furniture=None, areas=False)
    rows = []
    for o in apt.openings:
        if o.state == "fill":
            sh.m_shape(o.poly(), (236, 200, 150), OCHRE, "A-WALL-NEW", lw=35)
            c = o.center
            sh.m_text(o.id, (c[0], c[1] + 4 * sh.scale), 2.0, OCHRE, TA.MIDDLE_CENTER)
            sh.expect(o.id)
            rows.append([o.id, o.name or "Заложить проём", f"{o.width:.0f} × {o.height:.0f}", f"{o.wall.t:.0f}",
                         f"{o.width * o.height / 1e6:.2f}"])
    for w in apt.walls:
        if w.state == "new":
            mid = w.at(w.length / 2, w.t / 2 + 3.0 * sh.scale)
            sh.m_text(w.id, mid, 2.0, TEAL, TA.MIDDLE_CENTER)
            sh.expect(w.id)
            holes = sum(o.width * o.height for o in apt.stage_openings("after") if o.wall.id == w.id)
            rows.append([w.id, "Новая перегородка", f"{w.length:.0f} × {apt.ceiling_h:.0f}", f"{w.t:.0f}",
                         f"{(w.length * apt.ceiling_h - holes) / 1e6:.2f}"])
            sh.dim(w.a, w.b, -(w.t / 2 + 320))
    for o in apt.openings:
        if o.state == "new":
            sh.expect(o.id)
            sh.dim(o.wall.at(o.s0), o.wall.at(o.s1), o.wall.t / 2 + 260)
            sh.m_text(o.id, (o.center[0] + 6 * sh.scale, o.center[1] - 3 * sh.scale), 1.9, TEAL)
    legend(sh, 26, sh.note_y, [("wall", "существующая стена"), ("new", "новая перегородка"), ("fill", "заложить проём")])
    notes(sh, "Привязки новых перегородок — от существующих стен, после обмера.\n"
              "Площадь перегородок — за вычетом проёмов.")
    sh.table(TX, 262, [("№", 14, 8), ("Работа", 78, 42), ("Размер, мм", 44, 20), ("Толщ.", 26, 8), ("м²", 28, 8)],
             rows or [["—", "Монтажа нет", "", "", ""]])
    return sh.save()


def sheet_furniture(book):
    apt = book.apt
    sh = plan_sheet(book, "АР-04", "План расстановки мебели и оборудования", status="РМ", section="АР",
                    subtitle="Номера — по таблице. Размеры предметов — габаритные, уточняются после выбора моделей.")
    numbered = plan_base(sh, apt, "after", furniture="numbers")
    outer_dims(sh, apt)
    rows = []
    for it in apt.items:
        if it.id in numbered:
            sh.expect(it.id)
            rows.append([numbered[it.id], it.id, it.name, f"{it.size[0]:.0f} × {it.size[1]:.0f} × {it.size[2]:.0f}"])
    rows.sort(key=lambda r: r[0])
    half = (len(rows) + 1) // 2
    cols = [("№", 8, 3), ("ID", 16, 8), ("Предмет", 44, 25), ("Ш × Г × В", 27, 14)]
    sh.table(TX, 262, cols, rows[:half], h=1.8, header_h=1.9)
    sh.table(TX + 97, 262, cols, rows[half:], h=1.8, header_h=1.9)
    notes(sh, "Пунктир — предметы выше головы: верхние шкафы, кондиционер. Проходы проверяются при выдвинутых стульях.",
          x=26.0, width=96)
    return sh.save()


def sheet_finishes(book):
    apt = book.apt
    sh = plan_sheet(book, "АР-05", "План полов и отделки", status="РМ", section="АР",
                    subtitle="Цвет заливки — материал пола. Образцы и выкрасы утверждаются до закупки.")
    for r in apt.rooms:
        sh.m_fill(r.polygon, tint(apt.material(r.floor)["color"], 0.45))
    plan_base(sh, apt, "after", furniture="ghost")
    rows = [[r.id, r.name, f"{r.area_m2:.1f}", apt.material(r.floor)["name"], apt.material(r.walls)["name"]] for r in apt.rooms]
    rows.append(["", "Итого", f"{apt.area_m2:.1f}", "", ""])
    sh.table(TX, 262, [("ID", 18, 8), ("Помещение", 38, 20), ("м²", 14, 6), ("Пол", 62, 32), ("Стены", 62, 32)], rows)
    notes(sh, "Матовые поверхности не темнее #323232: иначе в тёмной палитре предметы сливаются в пятно.",
          x=26.0, width=96)
    return sh.save()


# ---------------------------------------------------------------------------- листы ЭЛ и ВК
def _axes(sh, g):
    st = g.steps
    col = (150, 110, 60)
    if st.get("kind") == "grid":
        x0, y0, x1, y1 = st["rect"]
        xs = sorted({round(p[1], 1) for p in g.points})
        ys = sorted({round(p[2], 1) for p in g.points})
        for x in xs:
            sh.m_pline([(x, y0), (x, y1)], col, "X-AXIS", lt="DASHDOT2")
        for y in ys:
            sh.m_pline([(x0, y), (x1, y)], col, "X-AXIS", lt="DASHDOT2")
        off = (y1 - ys[-1]) + 150
        sh.dim((x0, ys[-1]), (xs[0], ys[-1]), off)
        for a, b in zip(xs, xs[1:]):
            sh.dim((a, ys[-1]), (b, ys[-1]), off)
        sh.dim((xs[-1], ys[-1]), (x1, ys[-1]), off)
        offx = (xs[0] - x0) + 150
        chain = [y0] + ys + [y1]
        for a, b in zip(chain, chain[1:]):
            sh.dim((xs[0], a), (xs[0], b), offx)
    elif st.get("kind") == "line":
        a, b = st["from"], st["to"]
        sh.m_pline([a, b], col, "X-AXIS", lt="DASHDOT2")
        chain = [a] + [(p[1], p[2]) for p in g.points] + [b]
        for p, q in zip(chain, chain[1:]):
            sh.dim(p, q, 420)


def sheet_lights(book):
    apt = book.apt
    sh = plan_sheet(book, "ЭЛ-01", "План светильников", status="РМ", section="ЭЛ",
                    subtitle="Точки стоят на осях с равным шагом и равными полями. Количество задаёт владелец, шаг считает программа.")
    plan_base(sh, apt, "after", furniture="ghost", areas=False)
    rows = []
    sw = {k: s.id for s in apt.by_system("switch") for k in s.extra["keys"]}
    for g in apt.lights:
        if g.type in ("spot",):
            _axes(sh, g)
        if g.path:
            sh.m_pline(g.path, RED if g.type == "washer" else OCHRE, "X-PT-LIGHT", lw=50,
                       lt="DASHED2" if g.type == "washer" else None)
            mid = ((g.path[0][0] + g.path[-1][0]) / 2, (g.path[0][1] + g.path[-1][1]) / 2)
            sh.m_text(g.id, (mid[0] - 2.2 * sh.scale, mid[1]), 1.6, OCHRE, TA.MIDDLE_CENTER, rot=90 if abs(g.path[0][0] - g.path[-1][0]) < 1 else 0)
            sh.expect(g.id, mid)
        for pid, x, y in g.points:
            sym_light(sh, (x, y), g.type)
            sh.expect(pid, (x, y))
        if g.points:
            x, y = g.points[0][1], g.points[0][2]
            sh.m_text(g.id, (x + 2.2 * sh.scale, y + 2.0 * sh.scale), 1.6, OCHRE)
        st = g.steps
        step = (f"{st['step_x']:.0f} × {st['step_y']:.0f}" if st.get("kind") == "grid"
                else f"{st['step']:.0f}" if st.get("kind") == "line" else "—")
        qty = f"{g.length_m:.2f} м" if g.path else f"{len(g.points)} шт."
        rows.append([g.id, g.name, TYPE_TITLE.get(g.type, g.type), qty, step, f"{g.lumens:.0f}", f"{g.cct}", sw.get(g.id, "—")])
    total = sum(g.lumens for g in apt.lights)
    rows.append(["", "Итого световой поток", "", "", "", f"{total:.0f}", "", ""])
    legend(sh, 26, sh.note_y, [("spot", "точечный светильник"), ("pendant", "подвес"), ("sconce", "бра"),
                               ("led", "светодиодная лента"), ("washer", "вошер в потолке"), ("axis", "ось раскладки")])
    notes(sh, "Ось и шаг показаны размерами. Вошер стоит в потолке перед рейками, а не внутри них: узел УЗ-01.")
    sh.table(TX, 262, [("Группа", 16, 7), ("Назначение", 50, 28), ("Тип", 22, 11), ("Кол-во", 19, 8),
                       ("Шаг, мм", 26, 12), ("лм", 18, 6), ("К", 16, 5), ("Клавиша", 22, 6)], rows, h=1.9, header_h=2.0)
    return sh.save()


def sheet_switches(book):
    apt = book.apt
    sh = plan_sheet(book, "ЭЛ-02", "План выключателей: какая клавиша что включает", status="РМ", section="ЭЛ",
                    subtitle="Пунктир ведёт от выключателя к группе света. Высота установки — в таблице.")
    plan_base(sh, apt, "after", furniture="ghost", areas=False)
    for g in apt.lights:
        for pid, x, y in g.points:
            sh.m_circle((x, y), 0.8 * sh.scale, OCHRE, layer="X-PT-LIGHT")
        if g.path:
            sh.m_pline(g.path, OCHRE, "X-PT-LIGHT", lw=35)
    rows = []
    for s in apt.by_system("switch"):
        for key in s.extra["keys"]:
            g = apt.light(key)
            tgt = (g.points[0][1], g.points[0][2]) if g.points else g.path[0]
            sh.m_pline([s.at, tgt], PURPLE, "X-PT-CTRL", lt="DASHED2")
        sym_switch(sh, s.at)
        put_label(sh, s.at, label_dir(apt, s), s.id, 1.6, PURPLE)
        sh.expect(s.id, s.at)
        for i, key in enumerate(s.extra["keys"], 1):
            rows.append([s.id, i, key, apt.light(key).name, f"{s.h:.0f}", s.label])
    legend(sh, 26, sh.note_y, [("switch", "выключатель"), ("spot", "группа света")])
    notes(sh, "Клавиши считаются слева направо. Высота — от чистого пола до центра рамки.")
    sh.table(TX, 262, [("Выкл.", 16, 7), ("Кл.", 10, 3), ("Группа", 18, 8), ("Что включает", 66, 36),
                       ("h, мм", 16, 6), ("Где", 64, 34)], rows, h=1.9)
    return sh.save()


def sheet_sockets(book):
    apt = book.apt
    socks = apt.by_system("socket")
    useful = sum(s.extra["n"] for s in socks)
    spare = sum(s.extra["spare"] for s in socks)
    sh = plan_sheet(book, "ЭЛ-03", f"План розеток: {useful} гнёзд в {len(socks)} рамках", status="РМ", section="ЭЛ",
                    subtitle="У каждой точки свой номер: он же в ведомости и на развёртке. Высота — от чистого пола.")
    plan_base(sh, apt, "after", furniture="ghost", areas=False)
    rows = []
    for s in socks:
        sym_socket(sh, s.at, s.extra["n"])
        put_label(sh, s.at, label_dir(apt, s), s.id, 1.5, BLUE)
        sh.expect(s.id, s.at)
        rows.append([s.id, s.extra["n"], f"{s.h:.0f}", s.label])
    legend(sh, 26, sh.note_y, [("sock", "одно гнездо"), ("sock2", "два и больше гнёзд в рамке")])
    notes(sh, f"Всего гнёзд: {useful}, из них резерв: {spare}. Номер точки ищется поиском по PDF.")
    half = (len(rows) + 1) // 2
    cols = [("ID", 14, 6), ("Гн.", 9, 3), ("h", 12, 5), ("Для чего", 60, 33)]
    sh.table(TX, 262, cols, rows[:half], h=1.8, header_h=1.9)
    sh.table(TX + 97, 262, cols, rows[half:], h=1.8, header_h=1.9)
    return sh.save()


def sheet_water(book):
    apt = book.apt
    sh = plan_sheet(book, "ВК-01", "План привязки сантехники", status="ЖД", section="ВК",
                    subtitle="Выводы показаны у стен. Положение стояков и уклоны подтверждает сантехник (ворота G04).")
    plan_base(sh, apt, "after", furniture="ghost", areas=False)
    rows = []
    for p in apt.by_system("water"):
        sym_water(sh, p.at)
        put_label(sh, p.at, label_dir(apt, p), p.id, 1.5, WATER)
        sh.expect(p.id, p.at)
        rows.append([p.id, p.label, p.extra["kind"], f"{p.h:.0f}"])
    legend(sh, 26, sh.note_y, [("water", "вывод воды и канализации")])
    notes(sh, "Высота — от чистого пола до оси вывода. Раковина стоит на оси двери санузла.")
    sh.table(TX, 262, [("ID", 16, 6), ("Прибор", 68, 36), ("Что подвести", 70, 36), ("h, мм", 20, 6)], rows)
    return sh.save()


ALL = [sheet_measure, sheet_demolition, sheet_construction, sheet_furniture, sheet_finishes,
       sheet_lights, sheet_switches, sheet_sockets, sheet_water]
