"""Лист A3: рамка, штамп, текст, таблицы, размеры, сохранение DXF и PDF.

Один лист — один DXF. Геометрия квартиры лежит в пространстве модели 1:1 в миллиметрах,
а рамка и подписи нарисованы там же, увеличенные в «масштаб листа» раз. Так лист целиком
открывается в любой CAD-программе, а печать рамки на A3 даёт заявленный масштаб.

Бумажные координаты — миллиметры от левого нижнего угла листа.
"""
from __future__ import annotations

import math
import re
import textwrap
from pathlib import Path

import ezdxf
from ezdxf.enums import TextEntityAlignment as TA
from ezdxf.fonts import fonts as _fonts
from ezdxf.math import BoundingBox2d

FONT_DIR = Path(__file__).resolve().parents[1] / "fonts"
FONT_FILE = FONT_DIR / "DejaVuSans.ttf"
_fonts.font_manager.build([str(FONT_DIR)], support_dirs=False)

W, H = 420.0, 297.0
INK = (25, 35, 45)
GREY = (110, 118, 124)
LIGHT = (176, 182, 186)
TEAL = (0, 104, 96)
BLUE = (31, 85, 149)
OCHRE = (176, 96, 16)
RED = (190, 40, 40)
GREEN = (30, 130, 60)
PURPLE = (120, 60, 150)
WATER = (20, 100, 200)

STATUS_RGB = {"ПР": GREEN, "РМ": BLUE, "ЖД": OCHRE, "ЭС": RED, "ИН": GREY}
STATUS_TXT = {"ПР": "К ПРОИЗВОДСТВУ", "РМ": "К РАЗМЕТКЕ ПОСЛЕ ОБМЕРА", "ЖД": "ЖДЁТ ДОКУМЕНТА ИЛИ СПЕЦИАЛИСТА",
              "ЭС": "ЭСКИЗ: НЕ ВЫПОЛНЯТЬ", "ИН": "ИНФОРМАЦИОННО"}

LAYERS = [  # имя, rgb, толщина линии в сотых мм
    ("A-WALL", INK, 50), ("A-WALL-NEW", TEAL, 50), ("A-WALL-DEMO", RED, 35), ("A-DOOR", INK, 18),
    ("A-GLAZ", BLUE, 18), ("I-FURN", (70, 78, 84), 18), ("I-FURN-THIN", (140, 146, 150), 9),
    ("I-ZONE-PATT", LIGHT, 0), ("A-ANNO-TEXT", INK, 13), ("A-ANNO-DIMS", (40, 40, 40), 9),
    ("A-ANNO-TTLB", INK, 50), ("A-ANNO-TTLB-THIN", INK, 13), ("X-PT-SOCK", BLUE, 25),
    ("X-PT-LIGHT", OCHRE, 25), ("X-PT-CTRL", PURPLE, 25), ("X-PT-WATER", WATER, 25),
    ("X-AXIS", (150, 110, 60), 9), ("X-TABLE", (60, 60, 60), 9), ("X-IMAGE", GREY, 9),
]


class Sheet:
    """Лист A3 альбомный. scale — сколько миллиметров модели в миллиметре бумаги (50 для 1:50)."""

    def __init__(self, book, code, title, scale=50.0, status="РМ", section="", subtitle="", plan_at=(40.0, 95.0)):
        self.book, self.code, self.title = book, code, title
        self.scale, self.status, self.section, self.subtitle = float(scale), status, section, subtitle
        self.ox, self.oy = -plan_at[0] * self.scale, -plan_at[1] * self.scale
        self.doc = self._new_doc()
        self.msp = self.doc.modelspace()
        self.images = []        # (path, px0, py0, px1, py1)
        self.expected = []      # (id, (x, y) | None) — что обязано находиться поиском
        self.frame()

    # ------------------------------------------------------------------ документ
    def _new_doc(self):
        doc = ezdxf.new("R2018", setup=True)
        doc.units = ezdxf.units.MM
        doc.header["$INSUNITS"] = 4
        doc.header["$MEASUREMENT"] = 1
        doc.header["$LTSCALE"] = 1.0
        doc.header["$LWDISPLAY"] = 1
        k = self.scale
        for name, pattern in (("DASHED2", [4.5 * k, 3.0 * k, -1.5 * k]), ("DOT2", [1.2 * k, 0.0, -1.2 * k]),
                              ("DASHDOT2", [9.0 * k, 6.0 * k, -1.2 * k, 0.0, -1.8 * k])):
            if name in doc.linetypes:
                doc.linetypes.remove(name)
            doc.linetypes.add(name, pattern=pattern, description=name)
        doc.styles.add("KIT", font=FONT_FILE.name)
        for name, rgb, lw in LAYERS:
            lay = doc.layers.add(name, lineweight=lw)
            lay.rgb = rgb
        hid = doc.layers.add("X-ID-INDEX")      # номера точек для поиска: не печатаются
        hid.off()
        hid.dxf.plot = 0
        return doc

    # ------------------------------------------------------------------ координаты
    def P(self, px, py):
        """Бумага → модель."""
        return self.ox + px * self.scale, self.oy + py * self.scale

    def to_paper(self, x, y):
        return (x - self.ox) / self.scale, (y - self.oy) / self.scale

    # ------------------------------------------------------------------ бумажные примитивы
    def text(self, s, px, py, h=2.5, rgb=INK, align=TA.LEFT, rot=0.0, layer="A-ANNO-TEXT"):
        return self.m_text(s, self.P(px, py), h, rgb, align, rot, layer)

    def lines(self, s, px, py, width_chars, h=2.3, step=None, rgb=INK):
        step = step or h * 1.55
        for para in str(s).split("\n"):
            for ln in (textwrap.wrap(para, width_chars, break_long_words=False, break_on_hyphens=False) or [""]):
                self.text(ln, px, py, h, rgb=rgb)
                py -= step
        return py

    def pline(self, pts, rgb=None, layer="A-ANNO-TTLB-THIN", close=False, lw=None, lt=None):
        return self.m_pline([self.P(*p) for p in pts], rgb, layer, close, lw, lt)

    def rect(self, x0, y0, x1, y1, rgb=None, layer="A-ANNO-TTLB-THIN", lw=None):
        return self.pline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], rgb=rgb, layer=layer, close=True, lw=lw)

    def fill(self, x0, y0, x1, y1, rgb, layer="I-ZONE-PATT"):
        return self.m_fill([self.P(x0, y0), self.P(x1, y0), self.P(x1, y1), self.P(x0, y1)], rgb, layer)

    # ------------------------------------------------------------------ примитивы модели
    def m_text(self, s, xy, h=2.0, rgb=INK, align=TA.LEFT, rot=0.0, layer="A-ANNO-TEXT"):
        t = self.msp.add_text(str(s), height=h * self.scale, rotation=rot, dxfattribs={"layer": layer, "style": "KIT"})
        t.rgb = rgb
        t.set_placement(xy, align=align)
        return t

    def m_pline(self, pts, rgb=None, layer="I-FURN", close=False, lw=None, lt=None):
        attrs = {"layer": layer}
        if lt:
            attrs["linetype"] = lt
        e = self.msp.add_lwpolyline(list(pts), close=close, dxfattribs=attrs)
        if rgb:
            e.rgb = rgb
        if lw is not None:
            e.dxf.lineweight = lw
        return e

    def m_fill(self, pts, rgb, layer="I-ZONE-PATT", holes=()):
        h = self.msp.add_hatch(dxfattribs={"layer": layer})
        h.set_solid_fill(color=7, rgb=rgb)
        h.paths.add_polyline_path(list(pts), is_closed=True)
        for hole in holes:
            h.paths.add_polyline_path(list(hole), is_closed=True)
        return h

    def m_circle(self, c, r, rgb=INK, fill=None, layer="A-ANNO-TEXT", lw=None):
        if fill:
            h = self.msp.add_hatch(dxfattribs={"layer": "I-ZONE-PATT"})
            h.set_solid_fill(color=7, rgb=fill)
            h.paths.add_polyline_path(arc_points(c, r, 0, 360, 24), is_closed=True)
        e = self.msp.add_circle(c, r, dxfattribs={"layer": layer})
        e.rgb = rgb
        if lw is not None:
            e.dxf.lineweight = lw
        return e

    def m_shape(self, geom, rgb, outline=None, layer="A-WALL", lw=None):
        """Заливка и контур shapely-геометрии (Polygon или MultiPolygon)."""
        for g in getattr(geom, "geoms", [geom]):
            if g.is_empty:
                continue
            ext = list(g.exterior.coords)[:-1]
            holes = [list(r.coords)[:-1] for r in g.interiors]
            if rgb:
                self.m_fill(ext, rgb, holes=holes)
            if outline:
                for ring in [ext] + holes:
                    self.m_pline(ring, outline, layer, close=True, lw=lw)

    # ------------------------------------------------------------------ размеры
    def dim(self, a, b, off, text=None, h=1.8, rgb=(40, 40, 40)):
        """Размерная линия между точками модели a и b со сдвигом off (мм модели, влево от a→b)."""
        L = math.dist(a, b)
        if L < 1:
            return
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        nx, ny = -uy, ux
        s = self.scale
        p, q = (a[0] + nx * off, a[1] + ny * off), (b[0] + nx * off, b[1] + ny * off)
        sign = 1 if off >= 0 else -1
        for src, dst in ((a, p), (b, q)):
            self.m_pline([(src[0] + nx * sign * 1.0 * s, src[1] + ny * sign * 1.0 * s),
                          (dst[0] + nx * sign * 1.2 * s, dst[1] + ny * sign * 1.2 * s)], rgb, "A-ANNO-DIMS")
        self.m_pline([(p[0] - ux * 1.2 * s, p[1] - uy * 1.2 * s), (q[0] + ux * 1.2 * s, q[1] + uy * 1.2 * s)], rgb, "A-ANNO-DIMS")
        for c in (p, q):                                   # засечки под 45°
            t = ((ux + nx) * 0.9 * s, (uy + ny) * 0.9 * s)
            self.m_pline([(c[0] - t[0], c[1] - t[1]), (c[0] + t[0], c[1] + t[1])], rgb, "A-ANNO-DIMS", lw=25)
        ang = math.degrees(math.atan2(uy, ux))
        if ang > 90.5 or ang <= -89.5:
            ang += 180
        ar = math.radians(ang)
        mid = ((p[0] + q[0]) / 2 - math.sin(ar) * 0.8 * s, (p[1] + q[1]) / 2 + math.cos(ar) * 0.8 * s)
        self.m_text(text if text is not None else f"{L:.0f}", mid, h, rgb, TA.BOTTOM_CENTER, rot=ang, layer="A-ANNO-DIMS")

    # ------------------------------------------------------------------ рамка и штамп
    def frame(self):
        meta = self.book.meta
        self.rect(20, 8, 412, 290, rgb=INK, layer="A-ANNO-TTLB", lw=50)
        x0, y0, x1, y1 = 220, 8, 412, 48
        self.rect(x0, y0, x1, y1, rgb=INK, layer="A-ANNO-TTLB", lw=35)
        for y in (18, 28, 38):
            self.pline([(x0, y), (x1, y)], rgb=INK)
        for x in (352, 372, 392):
            self.pline([(x, y0), (x, 28)], rgb=INK)
        self.pline([(262, y0), (262, y1)], rgb=INK)
        self.text(meta.get("name", ""), 266, 41.2, 2.4, rgb=TEAL)
        self.text("Дизайн-проект и рабочая документация интерьера", 266, 31.2, 2.0, rgb=GREY)
        parts = textwrap.wrap(self.title, 44)[:2] or [""]
        th = min(2.8, 82.0 / max(1.0, max(len(v) for v in parts) * 0.62))
        if len(parts) == 1:
            self.text(parts[0], 266, 21.4, th)
        else:
            th = min(th, 2.2)
            self.text(parts[0], 266, 24.0, th)
            self.text(parts[1], 266, 20.0, th)
        self.text(f"{meta.get('release', '')} · {meta.get('date', '')}", 223, 41.2, 2.0)
        self.text(f"Автор: {meta.get('author', '')}"[:26], 223, 31.2, 1.7, rgb=GREY)
        self.text("Владелец: согласует", 223, 21.4, 1.7, rgb=GREY)
        self.text("Спец.: по воротам", 223, 11.4, 1.7, rgb=GREY)
        self.text("Лист", 355, 23.6, 1.7, rgb=GREY)
        self.text(self.code, 355, 11.2, 3.0, rgb=TEAL)
        self.text("Масштаб", 375, 23.6, 1.7, rgb=GREY)
        self.text("—" if self.scale == 1.0 else f"1:{self.scale:g}", 375, 11.2, 2.6)
        self.text("Раздел", 395, 23.6, 1.7, rgb=GREY)
        self.text(self.section, 395, 11.2, 2.6)
        rgb = STATUS_RGB[self.status]
        self.rect(264, 10, 350, 17, rgb=rgb, lw=35)
        self.text("Статус: " + STATUS_TXT[self.status], 266, 11.9, 2.1, rgb=rgb)
        self.text(str(meta.get("name", "")).upper(), 22, 284.2, 2.3, rgb=TEAL)
        self.text(self.title, 22, 276.2, 5.0)
        if self.subtitle:
            self.lines(self.subtitle, 22, 270.2, 150, 2.2, rgb=GREY)
        self.text(self.code, 410, 284.2, 3.4, rgb=TEAL, align=TA.RIGHT)

    # ------------------------------------------------------------------ таблица
    def table(self, x, y, cols, rows, h=2.1, header_h=2.2, row_pad=1.2, max_y=52.0, zebra=True):
        """cols: [(заголовок, ширина мм, перенос по знакам)]. Возвращает (y_конца, сколько строк вошло)."""
        widths = [c[1] for c in cols]
        x1 = x + sum(widths)
        y_top = y
        step = h * 1.5
        hl = [textwrap.wrap(c[0], c[2], break_long_words=False) or [""] for c in cols]
        hh = max(len(v) for v in hl) * header_h * 1.5 + row_pad * 2
        self.fill(x, y - hh, x1, y, (226, 236, 234))
        cx = x
        for (_, w_, _), lines_ in zip(cols, hl):
            yy = y - row_pad - header_h
            for ln in lines_:
                self.text(ln, cx + 1.0, yy, header_h, rgb=TEAL)
                yy -= header_h * 1.5
            cx += w_
        self.pline([(x, y), (x1, y)], rgb=INK, layer="X-TABLE")
        y -= hh
        self.pline([(x, y), (x1, y)], rgb=INK, layer="X-TABLE")
        drawn = 0
        for r_i, row in enumerate(rows):
            wrapped = [textwrap.wrap(str(v), c[2], break_long_words=True) or [""] for v, c in zip(row, cols)]
            rh = max(len(v) for v in wrapped) * step + row_pad * 2
            if y - rh < max_y:
                break
            if zebra and r_i % 2 == 1:
                self.fill(x, y - rh, x1, y, (246, 248, 248))
            cx = x
            for lines_, w_ in zip(wrapped, widths):
                yy = y - row_pad - h
                for ln in lines_:
                    self.text(ln, cx + 1.0, yy, h)
                    yy -= step
                cx += w_
            y -= rh
            self.pline([(x, y), (x1, y)], rgb=(180, 186, 188), layer="X-TABLE")
            drawn += 1
        cx = x
        for w_ in widths + [0]:
            self.pline([(cx, y), (cx, y_top)], rgb=(150, 156, 160), layer="X-TABLE")
            cx += w_
        return y, drawn

    # ------------------------------------------------------------------ картинка
    def image(self, path, px0, py0, px1, py1):
        """Вписывает картинку в прямоугольник с сохранением пропорций."""
        from PIL import Image
        path = Path(path)
        with Image.open(path) as im:
            iw, ih = im.size
        bw, bh = px1 - px0, py1 - py0
        k = min(bw / iw, bh / ih)
        w, h = iw * k, ih * k
        x0, y0 = px0 + (bw - w) / 2, py0 + (bh - h) / 2
        self.images.append((path, x0, y0, x0 + w, y0 + h))
        self.rect(x0, y0, x0 + w, y0 + h, rgb=GREY, layer="X-IMAGE")
        return x0, y0, x0 + w, y0 + h

    # ------------------------------------------------------------------ номера для поиска
    def expect(self, pid, xy=None):
        self.expected.append((pid, xy))

    def _id_index(self):
        """Каждый ожидаемый номер должен находиться поиском в PDF. Если он не напечатан
        на листе, пишем его невидимым текстом в точке символа: лист остаётся чистым."""
        have = " ".join(e.dxf.text for e in self.msp.query("TEXT"))
        k = 0
        for pid, xy in self.expected:
            if re.search(rf"(?<![\w\-]){re.escape(pid)}(?![\w\-])", have):
                continue
            if xy is None:
                xy = self.P(24 + (k % 30) * 12.0, 10.5 + (k // 30) * 1.6)
                k += 1
            self.msp.add_text(pid, height=1.0 * self.scale, dxfattribs={"layer": "X-ID-INDEX"}).set_placement(xy)

    # ------------------------------------------------------------------ сохранение
    def save(self, stem=None):
        stem = stem or safe_stem(f"{self.code}_{self.title}")
        self._id_index()
        cad = self.book.out / "cad"
        pdf_dir = self.book.out / "pdf" / "sheets"
        cad.mkdir(parents=True, exist_ok=True)
        pdf_dir.mkdir(parents=True, exist_ok=True)
        for path, x0, y0, x1, y1 in self.images:
            from PIL import Image
            with Image.open(path) as im:
                size = im.size
            rel = Path("..") / path.resolve().relative_to(self.book.out.resolve()) if _inside(path, self.book.out) else path
            idef = self.doc.add_image_def(filename=str(rel), size_in_pixel=size)
            self.msp.add_image(idef, insert=self.P(x0, y0), size_in_units=((x1 - x0) * self.scale, (y1 - y0) * self.scale),
                               dxfattribs={"layer": "X-IMAGE"})
        path = cad / f"{stem}.dxf"
        self.doc.set_modelspace_vport(height=H * self.scale, center=self.P(W / 2, H / 2))
        self.doc.saveas(path)
        loaded = ezdxf.readfile(path)
        audit = loaded.audit()
        if audit.errors:
            raise RuntimeError(f"Ошибки проверки DXF в {stem}: {audit.errors}")
        pdf = pdf_dir / f"{stem}.pdf"
        _render(loaded, pdf, (self.ox, self.oy), self.scale)
        _overlay(loaded, pdf, (self.ox, self.oy), self.scale, self.images)
        self.book.register(self, stem, path, pdf)
        return path, pdf


def _inside(path, root):
    try:
        Path(path).resolve().relative_to(Path(root).resolve())
        return True
    except ValueError:
        return False


def safe_stem(s):
    s = re.sub(r"[^\w\-.А-Яа-яЁё]+", "_", s, flags=re.U).strip("_")
    return s[:60]


def arc_points(c, r, a0, a1, n=16):
    return [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def _render(doc, pdf_path, origin, scale):
    from ezdxf.addons.drawing import Frontend, RenderContext, config, pymupdf
    from ezdxf.addons.drawing import layout as dlayout
    ctx = RenderContext(doc)
    backend = pymupdf.PyMuPdfBackend()
    cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE,
                               color_policy=config.ColorPolicy.COLOR,
                               lineweight_policy=config.LineweightPolicy.ABSOLUTE,
                               lineweight_scaling=1.0, min_lineweight=0.09,
                               hatch_policy=config.HatchPolicy.NORMAL)
    Frontend(ctx, backend, config=cfg).draw_layout(doc.modelspace(), filter_func=lambda e: e.dxftype() != "IMAGE")
    page = dlayout.Page(W, H, dlayout.Units.mm, margins=dlayout.Margins.all(0))
    settings = dlayout.Settings(fit_page=True)
    ox, oy = origin
    box_ = BoundingBox2d([(ox, oy), (ox + W * scale, oy + H * scale)])
    pdf_path.write_bytes(backend.get_pdf_bytes(page, settings=settings, render_box=box_))


def _overlay(doc, pdf_path, origin, scale, images=()):
    """Картинки и невидимый текстовый слой: PDF можно искать и копировать."""
    import pymupdf
    ox, oy = origin
    k = 72 / 25.4
    pd = pymupdf.open(pdf_path)
    page = pd[0]
    for path, x0, y0, x1, y1 in images:           # в PDF кладём JPEG: комплект остаётся лёгким
        import io

        from PIL import Image
        buf = io.BytesIO()
        with Image.open(path) as im:
            im.convert("RGB").save(buf, "JPEG", quality=86)
        page.insert_image(pymupdf.Rect(x0 * k, (H - y1) * k, x1 * k, (H - y0) * k), stream=buf.getvalue())
    page.insert_font(fontname="kit", fontfile=str(FONT_FILE))
    for e in doc.modelspace().query("TEXT"):
        try:
            x, y = e.dxf.insert.x, e.dxf.insert.y
            if e.dxf.halign or e.dxf.valign:
                x, y = e.dxf.align_point.x, e.dxf.align_point.y
            px, py = (x - ox) / scale, (y - oy) / scale
            h = max(e.dxf.height / scale, 0.5)
            if not (0 <= px <= W and 0 <= py <= H):
                continue
            page.insert_text((px * k, (H - py) * k), e.dxf.text, fontsize=h * k * 1.2, fontname="kit", render_mode=3)
        except Exception:
            continue
    pd.subset_fonts()
    tmp = pdf_path.with_suffix(".t.pdf")
    pd.save(tmp, deflate=True, garbage=3)
    pd.close()
    tmp.replace(pdf_path)


class Book:
    """Комплект: реестр листов, общий PDF с закладками."""

    def __init__(self, apt, out):
        self.apt, self.meta = apt, apt.meta
        self.out = Path(out)
        self.sheets = []        # dict(code, title, status, stem, dxf, pdf, expected)

    def sheet(self, code, title, **kw):
        return Sheet(self, code, title, **kw)

    def register(self, sheet, stem, dxf, pdf):
        self.sheets = [s for s in self.sheets if s["stem"] != stem]
        self.sheets.append(dict(code=sheet.code, title=sheet.title, status=sheet.status, stem=stem, dxf=dxf, pdf=pdf,
                                expected=[pid for pid, _ in sheet.expected]))

    def merge(self, order, name):
        import pymupdf
        by_code = {}
        for s in self.sheets:
            by_code.setdefault(s["code"].split(".")[0], []).append(s)
        out = pymupdf.open()
        toc = []
        ordered = []
        for prefix in order:
            for key in sorted(k for k in by_code if k.startswith(prefix)):
                for s in sorted(by_code[key], key=lambda v: v["code"]):
                    if s in ordered:
                        continue
                    ordered.append(s)
        for s in ordered:
            with pymupdf.open(s["pdf"]) as one:
                out.insert_pdf(one)
            toc.append([1, f"{s['code']} · {s['title']}", len(out)])
        out.set_toc(toc)
        path = self.out / "pdf" / name
        out.save(path, deflate=True, garbage=3)
        out.close()
        self.sheets = ordered
        return path
