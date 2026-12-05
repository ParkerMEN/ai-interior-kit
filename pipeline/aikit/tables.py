"""Общие листы, ведомости, узел и листы визуализаций."""
from __future__ import annotations

import math
from pathlib import Path

from ezdxf.enums import TextEntityAlignment as TA

from .model import SYSTEM_TITLE, hex_rgb
from .plans import TYPE_TITLE
from .sheet import GREEN, GREY, INK, OCHRE, RED, STATUS_RGB, STATUS_TXT, TEAL

LIMITS = [
    "Обмер. Все размеры в комплекте — эскиз, пока замерщик не подтвердил их на месте.",
    "Инженеров. Электрику, воду, вентиляцию, отопление и кондиционеры считает специалист.",
    "Согласования. Перенос проёмов, мокрых зон и газа решают конструктор и управляющая компания.",
    "Местные нормы. Требования зависят от страны и дома; сверяйте их с первоисточником.",
    "Прораба. Комплект — задание и чертежи, а не замена человеку на объекте.",
]


def _paper(book, code, title, **kw):
    return book.sheet(code, title, scale=1.0, plan_at=(0.0, 0.0), **kw)


def paged(book, code, title, cols, rows, x=24.0, y=262.0, **kw):
    out, rest, n = [], list(rows), 0
    pages = []
    while rest or not pages:
        n += 1
        sh = _paper(book, f"{code}.{n}", title, **kw)
        _, drawn = sh.table(x, y, cols, rest)
        pages.append((sh, drawn))
        rest = rest[drawn:] if drawn else []
        if not drawn:
            break
    for i, (sh, _) in enumerate(pages, 1):
        if len(pages) == 1:
            sh.code = code
            sh.msp.delete_all_entities()
            sh.frame()
            sh.table(x, y, cols, rows)
        else:
            sh.text(f"лист {i} из {len(pages)}", 410, 270.0, 2.0, rgb=GREY, align=TA.RIGHT)
        out.append(sh)
    return out


# ---------------------------------------------------------------------------- общие
def sheet_title(book, checks):
    apt = book.apt
    m = apt.meta
    sh = _paper(book, "ОБ-00", "Титул", status="ИН", section="ОБ")
    sh.text(m.get("name", ""), 30, 236, 11.0, rgb=TEAL)
    sh.text("Дизайн-проект и рабочая документация интерьера", 30, 222, 5.0)
    sh.text(f"{m.get('release', '')} · {m.get('date', '')} · {m.get('author', '')}", 30, 211, 3.2, rgb=GREY)
    y = sh.lines(m.get("basis", ""), 30, 198, 110, 3.2, rgb=RED)
    socks = checks["sockets"]["total"]
    facts = [("Площадь", f"{apt.area_m2:.1f} м²"), ("Помещений", str(len(apt.rooms))), ("Высота потолка", f"{apt.ceiling_h:.0f} мм"),
             ("Точек света", str(len(apt.by_system('light')))), ("Розеток", f"{socks['sockets']} гнёзд в {socks['frames']} рамках"),
             ("Выводов воды", str(len(apt.by_system('water')))), ("Ворот перед работами", str(len(apt.gates)))]
    y -= 6
    for k, v in facts:
        sh.text(k, 30, y, 3.0, rgb=GREY)
        sh.text(v, 86, y, 3.0)
        y -= 7.2
    sh.text("Чего этот комплект не заменяет", 222, 236, 4.2, rgb=TEAL)
    yy = 226.0
    for line in LIMITS:
        yy = sh.lines("— " + line, 222, yy, 66, 2.7) - 2.4
    sh.text("Статусы листов", 222, yy - 4, 3.4, rgb=TEAL)
    yy -= 12
    for code, txt in STATUS_TXT.items():
        sh.fill(222, yy - 0.8, 228, yy + 3.2, STATUS_RGB[code])
        sh.text(txt.capitalize(), 232, yy, 2.6)
        yy -= 6.6
    return sh.save()


def sheet_general(book):
    apt = book.apt
    sh = _paper(book, "ОБ-02", "Общие указания и ворота перед работами", status="ПР", section="ОБ",
                subtitle="Ворота — условие начала работ: пока документ или замер не получен, работы за воротами не начинают.")
    text = ("1. Размеры — в миллиметрах, высоты — от чистого пола.\n"
            "2. Геометрия взята из одного файла конфигурации: планы, развёртки, ведомости, IFC и 3D всегда совпадают.\n"
            "3. У каждой розетки, выключателя, светильника и вывода воды есть номер. Он одинаков на плане, развёртке "
            "и в ведомости и находится поиском по PDF.\n"
            "4. Статус листа стоит в штампе. «К производству» — можно выполнять. «К разметке после обмера» — только после "
            "ворот G01. «Ждёт документа или специалиста» — см. таблицу ворот. «Эскиз» — не выполнять.\n"
            "5. Любое расхождение чертежа с объектом решается в пользу объекта: остановиться и спросить.")
    sh.lines(text, 24, 258, 92, 2.5)
    rows = [[g["id"], g["title"], g["need"], g["who"], g["blocks"]] for g in apt.gates]
    sh.table(206, 262, [("№", 12, 4), ("Ворота", 34, 17), ("Что нужно", 62, 32), ("Кто подтверждает", 40, 20), ("Что блокируется", 56, 29)],
             rows, h=1.9, header_h=2.0)
    return sh.save()


def sheet_toc(book, order):
    rows = []
    for prefix in order:
        for s in sorted((s for s in book.sheets if s["code"].startswith(prefix)), key=lambda v: v["code"]):
            rows.append([s["code"], s["title"], STATUS_TXT[s["status"]].capitalize()])
    rows.insert(1 if rows and rows[0][0] == "ОБ-00" else 0, ["ОБ-01", "Состав комплекта", STATUS_TXT["ИН"].capitalize()])
    half = (len(rows) + 1) // 2
    sh = _paper(book, "ОБ-01", "Состав комплекта", status="ИН", section="ОБ",
                subtitle=f"Листов: {len(rows)}. У каждого листа есть PDF и редактируемый DXF с тем же именем.")
    cols = [("Лист", 18, 9), ("Название", 110, 60), ("Статус", 60, 32)]
    sh.table(24, 262, cols, rows[:half])
    sh.table(216, 262, cols, rows[half:], max_y=52.0)
    return sh.save()


# ---------------------------------------------------------------------------- ведомости
def sheet_rooms(book, checks):
    apt = book.apt
    sh = _paper(book, "ВД-01", "Помещения, отделка и палитра", status="РМ", section="ВД",
                subtitle="Палитра проверена правилом: матовые поверхности не темнее порога, иначе тёмное сливается в пятно.")
    rows = [[r.id, r.name, f"{r.area_m2:.2f}", f"{r.perimeter_m:.2f}", apt.material(r.floor)["name"],
             apt.material(r.walls)["name"], apt.material("ceiling")["name"]] for r in apt.rooms]
    rows.append(["", "Итого", f"{apt.area_m2:.2f}", "", "", "", ""])
    y, _ = sh.table(24, 262, [("ID", 18, 9), ("Помещение", 36, 19), ("м²", 16, 7), ("Периметр, м", 22, 8), ("Пол", 52, 27),
                              ("Стены", 52, 27), ("Потолок", 48, 25)], rows)
    pal = {m["material"]: m for m in checks["palette"]["materials"]}
    x, yy = 24.0, y - 14.0
    sh.text(f"Палитра · порог матового: {checks['palette']['floor']}", 24, yy + 6, 3.0, rgb=TEAL)
    for i, (key, m) in enumerate(apt.materials.items()):
        cx = x + (i % 6) * 64.0
        cy = yy - (i // 6) * 15.0
        sh.fill(cx, cy - 8, cx + 12, cy, hex_rgb(m["color"]))
        sh.rect(cx, cy - 8, cx + 12, cy, rgb=INK)
        sh.text(m["name"][:30], cx + 14, cy - 3.0, 1.8)
        ok = pal[key]["ok"]
        sh.text(f"{m['color']} · {'матовый' if pal[key]['matte'] else 'глянец'}" + ("" if ok else " · ТЕМНЕЕ ПОРОГА"),
                cx + 14, cy - 6.6, 1.6, rgb=GREY if ok else RED)
    return sh.save()


def sheets_points(book):
    apt = book.apt
    names = {r.id: r.name for r in apt.rooms}
    rows = []
    for p in sorted(apt.points, key=lambda v: (v.system, v.id)):
        what = p.label
        if p.system == "socket":
            what = f"{p.label} · гнёзд: {p.extra['n']}"
        elif p.system == "switch":
            what = f"{p.label} · клавиши: {', '.join(p.extra['keys'])}"
        elif p.system == "water":
            what = f"{p.label} · {p.extra['kind']}"
        rows.append([p.id, SYSTEM_TITLE[p.system], names.get(p.room, p.room), f"{p.at[0]:.0f}", f"{p.at[1]:.0f}", f"{p.h:.0f}",
                     what, ", ".join(apt.sheets_for(p))])
    cols = [("ID", 22, 10), ("Система", 26, 13), ("Помещение", 36, 19), ("X, мм", 18, 7), ("Y, мм", 18, 7), ("h, мм", 18, 7),
            ("Назначение", 168, 96), ("Листы", 60, 30)]
    pages = paged(book, "ВД-02", "Единая ведомость точек", cols, rows, status="РМ", section="ВД",
                  subtitle="X и Y — от внутреннего левого нижнего угла квартиры, h — от чистого пола.")
    return [sh.save() for sh in pages], rows


def sheet_lights(book):
    apt = book.apt
    sw = {k: s.id for s in apt.by_system("switch") for k in s.extra["keys"]}
    names = {r.id: r.name for r in apt.rooms}
    rows = []
    for g in apt.lights:
        qty = f"{g.length_m:.2f} м" if g.path else f"{len(g.points)} шт."
        each = f"{g.lm_per_m:.0f} лм/м" if g.path else f"{g.lm:.0f} лм"
        ids = g.id if g.path or len(g.points) == 1 else f"{g.points[0][0]} … {g.points[-1][0]}"
        rows.append([g.id, g.name, names.get(g.room, g.room), TYPE_TITLE.get(g.type, g.type), qty, each, f"{g.lumens:.0f}",
                     f"{g.cct}", sw.get(g.id, "—"), ids])
    rows.append(["", "Итого", "", "", "", "", f"{sum(g.lumens for g in apt.lights):.0f}", "", "", ""])
    sh = _paper(book, "ВД-03", "Ведомость светильников", status="РМ", section="ВД",
                subtitle="Поток группы — произведение потока точки на количество. Модели светильников выбираются под поток и температуру.")
    cols = [("Группа", 18, 8), ("Назначение", 62, 34), ("Помещение", 36, 19), ("Тип", 24, 12), ("Кол-во", 22, 9),
            ("Поток точки", 28, 12), ("Поток группы, лм", 30, 8), ("К", 16, 5), ("Клавиша", 22, 8), ("Номера точек", 62, 32)]
    sh.table(24, 262, cols, rows)
    return sh.save(), rows


def sheet_items(book):
    apt = book.apt
    names = {r.id: r.name for r in apt.rooms}
    rows = [[it.id, it.name, names.get(it.room, it.room), f"{it.size[0]:.0f}", f"{it.size[1]:.0f}", f"{it.size[2]:.0f}",
             f"{it.z:.0f}", apt.material(it.material)["name"]] for it in apt.items]
    cols = [("ID", 22, 10), ("Предмет", 96, 54), ("Помещение", 40, 21), ("Ш, мм", 20, 7), ("Г, мм", 20, 7), ("В, мм", 20, 7),
            ("Низ, мм", 20, 7), ("Материал", 100, 56)]
    pages = paged(book, "ВД-04", "Спецификация мебели и оборудования", cols, rows, status="РМ", section="ВД",
                  subtitle="Габариты — для проверки проходов. Точные размеры — после выбора моделей и обмера.")
    return [sh.save() for sh in pages], rows


def sheet_checks(book, checks):
    sh = _paper(book, "ВД-05", "Проверки проекта", status="ИН", section="ВД",
                subtitle="Каждая проверка считается программой и сохраняется в qa/checks.json: число можно перепроверить.")
    rows = []

    def add(name, res, text):
        if res is not None:
            rows.append(["ДА" if res["ok"] else "НЕТ", name, text])

    tv = checks.get("tv_angle")
    if tv:
        add("Размер ТВ по углу обзора", tv,
            f"ТВ {tv['diagonal_in']:.0f}″ с {tv['distance_mm']} мм занимает {tv['angle_deg']}° при норме "
            f"{tv['range_deg'][0]:.0f}–{tv['range_deg'][1]:.0f}°. Под это расстояние подходит диагональ "
            f"{tv['diagonal_for_range_in'][0]}–{tv['diagonal_for_range_in'][1]}″.")
    la = checks["light_axes"]
    add("Свет на осях с равным шагом", la,
        "; ".join(f"{g['group']}: шаг {' × '.join(str(v) for v in g['step_mm'])}" for g in la["groups"]))
    pal = checks["palette"]
    add("Палитра без матового чёрного", pal,
        f"Порог {pal['floor']}. Темнее порога: {', '.join(pal['too_dark']) or 'нет'}.")
    ds = checks["door_on_sink"]
    add("Вход в санузел — на раковину", ds,
        "; ".join(f"дверь {p['door']} и раковина {p['vanity']}: смещение {p['offset_mm']} мм" for p in ds["pairs"]) or "санузла нет")
    ws = checks.get("washer")
    if ws:
        add("Вошер перед рейками", ws, f"{ws['light']} стоит в {ws['offset_from_slats_mm']} мм от реек, в плоскости потолка: "
                                       f"{'да' if ws['in_ceiling'] else 'нет'}.")
    sk = checks["sockets"]
    add("Розетки", sk, f"{sk['total']['sockets']} гнёзд в {sk['total']['frames']} рамках, резерв {sk['total']['spare']}. " +
        "; ".join(f"{k}: {v['sockets']}" for k, v in sk["by_room"].items()))
    cc = checks.get("crosscheck")
    if cc:
        add("Сверка номеров точек по листам", cc, f"Проверено пар «точка — лист»: {cc['checked_pairs']}, пропусков: {len(cc['missing'])}.")
    y, _ = sh.table(24, 262, [("Итог", 16, 5), ("Проверка", 70, 36), ("Что получилось", 300, 170)], rows, h=2.3, header_h=2.3)
    for i, r in enumerate(rows):
        pass
    sh.text("Проверки 3D — лучи камер, доля чёрного в кадре, ошибки консоли браузера — лежат в qa/ после сборки сцены.",
            24, y - 8, 2.4, rgb=GREY)
    return sh.save()


# ---------------------------------------------------------------------------- узел
def sheet_washer(book, checks):
    apt = book.apt
    cfg = apt.details.get("washer")
    if not cfg:
        return None
    ws = checks["washer"]
    g, sl = apt.light(cfg["light"]), apt.item(cfg["slats"])
    off, depth = float(ws["offset_from_slats_mm"]), float(cfg.get("slat_depth", sl.size[1]))
    sh = book.sheet("УЗ-01", "Узел: вошер в потолке перед рейками", scale=10.0, status="ЖД", section="УЗ", plan_at=(0.0, 0.0),
                    subtitle="Подсветку не прячут внутри реек: там она светит только полосу у потолка, а стена остаётся тёмной.")
    H, top, span = 1300.0, 1300.0, 1250.0

    def section(px, py, good):
        O = sh.P(px, py)
        wall_x = span
        sh.m_fill([(O[0] + wall_x, O[1]), (O[0] + wall_x + 150, O[1]), (O[0] + wall_x + 150, O[1] + top + 120), (O[0] + wall_x, O[1] + top + 120)],
                  (190, 194, 198))
        sh.m_fill([(O[0] - 60, O[1] + top), (O[0] + wall_x, O[1] + top), (O[0] + wall_x, O[1] + top + 120), (O[0] - 60, O[1] + top + 120)],
                  (210, 214, 216))
        sx = wall_x - depth
        cone = (255, 236, 170)
        if good:
            lx = sx - off
            sh.m_fill([(O[0] + lx, O[1] + top), (O[0] + sx, O[1] + top - 40), (O[0] + sx, O[1])], cone)
            sh.m_fill([(O[0] + lx - 40, O[1] + top), (O[0] + lx + 40, O[1] + top), (O[0] + lx + 40, O[1] + top + 45), (O[0] + lx - 40, O[1] + top + 45)], OCHRE)
            sh.dim((O[0] + lx, O[1] + top + 160), (O[0] + sx, O[1] + top + 160), 0, text=f"{off:.0f}")
            sh.m_text("вошер в потолке", (O[0] + lx, O[1] + top + 260), 2.2, OCHRE, TA.MIDDLE_CENTER)
            sh.m_text("свет идёт по всей высоте реек", (O[0] + 180, O[1] + 520), 2.2, GREEN)
        else:
            sh.m_fill([(O[0] + sx, O[1] + top), (O[0] + sx + depth, O[1] + top), (O[0] + sx + depth, O[1] + top - 150), (O[0] + sx, O[1] + top - 190)], cone)
            sh.m_fill([(O[0] + sx + 6, O[1] + top - 26), (O[0] + sx + depth - 6, O[1] + top - 26), (O[0] + sx + depth - 6, O[1] + top),
                       (O[0] + sx + 6, O[1] + top)], RED)
            sh.m_text("лента внутри реек", (O[0] + sx - 60, O[1] + top - 60), 2.2, RED, TA.MIDDLE_RIGHT)
            sh.m_text("ниже полосы стена тёмная", (O[0] + sx - 60, O[1] + 520), 2.2, RED, TA.MIDDLE_RIGHT)
        sh.m_pline([(O[0] + sx, O[1]), (O[0] + sx, O[1] + top), (O[0] + wall_x, O[1] + top), (O[0] + wall_x, O[1])], INK, "I-FURN", lw=35)
        for i in range(1, 26):
            z = top * i / 26
            sh.m_pline([(O[0] + sx, O[1] + z), (O[0] + wall_x, O[1] + z)], (150, 120, 96), "I-FURN-THIN")
        sh.m_pline([(O[0] - 60, O[1] + top), (O[0] + sx, O[1] + top)], INK, "A-WALL", lw=50)
        sh.m_pline([(O[0] + wall_x, O[1]), (O[0] + wall_x, O[1] + top)], INK, "A-WALL", lw=50)
        sh.m_text("ТАК ДЕЛАЕМ" if good else "ТАК НЕ ДЕЛАЕМ", (O[0] - 60, O[1] - 80), 3.4, GREEN if good else RED)
        sh.m_text("рейки", (O[0] + wall_x + 190, O[1] + 300), 2.0, GREY)
        sh.m_text("потолок", (O[0] + 60, O[1] + top + 60), 2.0, GREY, TA.MIDDLE_LEFT)

    section(34, 96, False)
    section(214, 96, True)
    rows = [["Группа света", g.id], ["Длина", f"{g.length_m:.2f} м"], ["Поток", f"{g.lm_per_m:.0f} лм/м"],
            ["Цветовая температура", f"{g.cct} К"], ["Отступ от реек", f"{off:.0f} мм"], ["Глубина реек", f"{depth:.0f} мм"],
            ["Проверка", "пройдена" if ws["ok"] else "НЕ ПРОЙДЕНА: " + ws["rule"]]]
    sh.table(24, 82, [("Параметр", 52, 28), ("Значение", 60, 32)], rows, max_y=12.0)
    sh.lines("Оптику и отступ подтверждают пробным включением на образце реек до монтажа потолка.", 150, 76, 60, 2.2, rgb=GREY)
    sh.expect(g.id)
    return sh.save()


# ---------------------------------------------------------------------------- визуализации
def sheets_viz(book):
    apt = book.apt
    rdir = book.out / "renders"
    cams = [(c, rdir / f"{c.id}.png") for c in apt.cameras if (rdir / f"{c.id}.png").exists()]
    out = []
    for n in range(0, len(cams), 2):
        pair = cams[n:n + 2]
        sh = _paper(book, f"ВИЗ-{n // 2 + 1:02d}", " · ".join(c.title for c, _ in pair), status="ИН", section="ВИЗ",
                    subtitle="Кадры посчитаны в Blender Cycles из той же модели, что и чертежи. Это иллюстрация, не источник размеров.")
        for i, (c, path) in enumerate(pair):
            x0 = 24.0 + i * 194.0
            box = sh.image(path, x0, 104.0, x0 + 188.0, 256.0)
            sh.text(f"{c.id} · {c.title} · {'день' if c.mode == 'day' else 'вечер'}", x0, box[1] - 6.0, 2.6, rgb=TEAL)
        out.append(sh.save())
    return out
