"""Модель квартиры: читает apartment.yaml и считает производную геометрию.

Всё, что знает конвейер о квартире, приходит отсюда. Единицы — миллиметры,
X вправо, Y вверх, высоты от чистого пола.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from shapely.geometry import Point as SPoint
from shapely.geometry import Polygon
from shapely.ops import unary_union

FACING = {"E": 0.0, "N": 90.0, "W": 180.0, "S": 270.0}
SYSTEM_TITLE = {"socket": "Розетка", "switch": "Выключатель", "light": "Свет", "water": "Вода"}


def _v(p):
    return float(p[0]), float(p[1])


@dataclass
class Wall:
    id: str
    a: tuple
    b: tuple
    t: float
    kind: str = "partition"
    state: str = "existing"

    @property
    def length(self):
        return math.hypot(self.b[0] - self.a[0], self.b[1] - self.a[1])

    @property
    def u(self):
        L = self.length
        return (self.b[0] - self.a[0]) / L, (self.b[1] - self.a[1]) / L

    @property
    def n(self):
        """Левая нормаль к направлению a→b."""
        ux, uy = self.u
        return -uy, ux

    def at(self, s, off=0.0):
        ux, uy = self.u
        nx, ny = self.n
        return self.a[0] + ux * s + nx * off, self.a[1] + uy * s + ny * off

    def rect(self, s0=0.0, s1=None, grow=0.0):
        s1 = self.length if s1 is None else s1
        h = self.t / 2 + grow
        return Polygon([self.at(s0, -h), self.at(s1, -h), self.at(s1, h), self.at(s0, h)])

    def project(self, p):
        ux, uy = self.u
        return (p[0] - self.a[0]) * ux + (p[1] - self.a[1]) * uy


@dataclass
class Opening:
    id: str
    wall: Wall
    type: str
    s0: float
    s1: float
    height: float = 2100.0
    sill: float = 0.0
    state: str = "existing"
    hinge: str = "start"
    opens: str = "left"
    name: str = ""

    @property
    def width(self):
        return self.s1 - self.s0

    @property
    def center(self):
        return self.wall.at((self.s0 + self.s1) / 2)

    def poly(self, grow=0.0):
        return self.wall.rect(self.s0, self.s1, grow)

    @property
    def hinge_point(self):
        return self.wall.at(self.s0 if self.hinge == "start" else self.s1)

    @property
    def latch_point(self):
        return self.wall.at(self.s1 if self.hinge == "start" else self.s0)

    @property
    def open_dir(self):
        nx, ny = self.wall.n
        return (nx, ny) if self.opens == "left" else (-nx, -ny)


@dataclass
class Edge:
    """Сторона помещения для развёртки. Смотрим изнутри: слева — конец b, справа — a."""
    room: "Room"
    index: int
    a: tuple
    b: tuple

    @property
    def length(self):
        return math.hypot(self.b[0] - self.a[0], self.b[1] - self.a[1])

    @property
    def letter(self):
        return "ABCDEFGHJKLM"[self.index]

    def locate(self, p):
        """(s вдоль развёртки слева направо, расстояние от стены внутрь)."""
        L = self.length
        ux, uy = (self.b[0] - self.a[0]) / L, (self.b[1] - self.a[1]) / L
        along = (p[0] - self.a[0]) * ux + (p[1] - self.a[1]) * uy
        inward = -(p[0] - self.a[0]) * uy + (p[1] - self.a[1]) * ux
        return L - along, inward


@dataclass
class Room:
    id: str
    name: str
    polygon: list
    floor: str = ""
    walls: str = ""
    labels: list = field(default_factory=list)

    @property
    def shape(self):
        return Polygon(self.polygon)

    @property
    def area_m2(self):
        return self.shape.area / 1e6

    @property
    def perimeter_m(self):
        return self.shape.length / 1e3

    @property
    def edges(self):
        pts = self.polygon
        return [Edge(self, i, pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]

    def nearest_edge(self, p, tol=250.0):
        best = None
        for e in self.edges:
            s, d = e.locate(p)
            if -tol <= d <= tol and -1.0 <= s <= e.length + 1.0:
                if best is None or abs(d) < abs(best[2]):
                    best = (e, s, d)
        return best


@dataclass
class Item:
    id: str
    kind: str
    name: str
    room: str
    at: tuple
    size: tuple
    z: float = 0.0
    facing: float = 90.0
    material: str = ""
    top: str = ""
    params: dict = field(default_factory=dict)
    seat: bool = False

    @property
    def axes(self):
        th = math.radians(self.facing)
        return (math.sin(th), -math.cos(th)), (math.cos(th), math.sin(th))

    def world(self, lx, ly):
        (ax, ay), (bx, by) = self.axes
        return self.at[0] + ax * lx + bx * ly, self.at[1] + ay * lx + by * ly

    def local_rect(self, x0, y0, x1, y1):
        return [self.world(x0, y0), self.world(x1, y0), self.world(x1, y1), self.world(x0, y1)]

    @property
    def footprint(self):
        w, d = self.size[0] / 2, self.size[1] / 2
        return self.local_rect(-w, -d, w, d)

    @property
    def shape(self):
        return Polygon(self.footprint)


@dataclass
class LightGroup:
    id: str
    room: str
    name: str
    type: str
    lm: float = 0.0
    lm_per_m: float = 0.0
    cct: int = 3000
    points: list = field(default_factory=list)   # [(id, x, y)]
    path: list = field(default_factory=list)     # линейный свет
    z: float | None = None
    steps: dict = field(default_factory=dict)    # для проверки равного шага

    @property
    def length_m(self):
        return sum(math.dist(a, b) for a, b in zip(self.path, self.path[1:])) / 1e3

    @property
    def lumens(self):
        return self.lm_per_m * self.length_m if self.path else self.lm * len(self.points)


@dataclass
class Pt:
    """Инженерная точка: то, что монтажник ищет на листе по номеру."""
    id: str
    system: str
    room: str
    at: tuple
    h: float
    label: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class Camera:
    id: str
    title: str
    eye: tuple
    target: tuple
    fov: float = 68.0
    mode: str = "day"


class Apartment:
    def __init__(self, cfg: dict, source: Path | None = None):
        self.cfg = cfg
        self.source = source
        self.meta = cfg.get("meta", {})
        self.ceiling_h = float(self.meta.get("ceiling_h", 2700))
        self.materials = cfg.get("materials", {})
        self.rooms = [Room(r["id"], r["name"], [_v(p) for p in r["polygon"]], r.get("floor", ""),
                           r.get("walls", ""), r.get("labels", [])) for r in cfg.get("rooms", [])]
        self.walls = [Wall(w["id"], _v(w["a"]), _v(w["b"]), float(w["t"]), w.get("kind", "partition"),
                           w.get("state", "existing")) for w in cfg.get("walls", [])]
        wmap = {w.id: w for w in self.walls}
        self.openings = []
        for o in cfg.get("openings", []):
            w = wmap[o["wall"]]
            c = w.project(_v(o["center"]))
            half = float(o["width"]) / 2
            self.openings.append(Opening(o["id"], w, o["type"], c - half, c + half, float(o.get("height", 2100)),
                                         float(o.get("sill", 0)), o.get("state", "existing"),
                                         o.get("hinge", "start"), o.get("opens", "left"), o.get("name", "")))
        self.items = []
        for f in cfg.get("furniture", []):
            facing = f.get("facing", "N")
            facing = FACING[facing] if isinstance(facing, str) else float(facing)
            self.items.append(Item(f["id"], f["kind"], f.get("name", f["id"]), f.get("room", ""), _v(f["at"]),
                                   tuple(float(v) for v in f["size"]), float(f.get("z", 0)), facing,
                                   f.get("material", ""), f.get("top", ""), f.get("params", {}) or {},
                                   bool(f.get("seat", False))))
        self.lights = [self._light(g) for g in cfg.get("lights", [])]
        self.cameras = [Camera(c["id"], c.get("title", c["id"]), tuple(c["eye"]), tuple(c["target"]),
                               float(c.get("fov", 68)), c.get("mode", "day")) for c in cfg.get("cameras", [])]
        self.gates = cfg.get("gates", [])
        self.measure = cfg.get("measure", [])
        self.checks = cfg.get("checks", {})
        self.details = cfg.get("details", {})
        self.points = self._points()

    # ------------------------------------------------------------------ загрузка
    @classmethod
    def load(cls, path):
        path = Path(path)
        return cls(yaml.safe_load(path.read_text(encoding="utf-8")), path)

    def _light(self, g):
        lay = g.get("layout", {})
        lg = LightGroup(g["id"], g.get("room", ""), g.get("name", g["id"]), g.get("type", "spot"),
                        float(g.get("lm", 0)), float(g.get("lm_per_m", 0)), int(g.get("cct", 3000)))
        lg.z = lay.get("z")
        pts = []
        if "grid" in lay:
            x0, y0, x1, y1 = lay["grid"]["rect"]
            nx, ny = int(lay["grid"]["nx"]), int(lay["grid"]["ny"])
            sx, sy = (x1 - x0) / nx, (y1 - y0) / ny
            pts = [(x0 + sx * (i + 0.5), y0 + sy * (j + 0.5)) for j in range(ny) for i in range(nx)]
            lg.steps = {"kind": "grid", "step_x": sx, "step_y": sy, "margin_x": sx / 2, "margin_y": sy / 2,
                        "nx": nx, "ny": ny, "rect": [x0, y0, x1, y1]}
        elif "line" in lay:
            a, b, n = _v(lay["line"]["from"]), _v(lay["line"]["to"]), int(lay["line"]["n"])
            L = math.dist(a, b)
            pts = [(a[0] + (b[0] - a[0]) * (i + 0.5) / n, a[1] + (b[1] - a[1]) * (i + 0.5) / n) for i in range(n)]
            lg.steps = {"kind": "line", "step": L / n, "margin": L / n / 2, "n": n, "from": a, "to": b}
        elif "points" in lay:
            pts = [_v(p) for p in lay["points"]]
            lg.steps = {"kind": "points"}
        elif "path" in lay:
            lg.path = [_v(p) for p in lay["path"]]
            lg.steps = {"kind": "path"}
        lg.points = [(f"{lg.id}-{i + 1:02d}" if len(pts) > 1 else lg.id, x, y) for i, (x, y) in enumerate(pts)]
        return lg

    def _points(self):
        out = []
        for s in self.cfg.get("sockets", []):
            out.append(Pt(s["id"], "socket", s.get("room", ""), _v(s["at"]), float(s.get("h", 300)), s.get("use", ""),
                          {"n": int(s.get("n", 1)), "spare": int(s.get("spare", 0))}))
        for s in self.cfg.get("switches", []):
            out.append(Pt(s["id"], "switch", s.get("room", ""), _v(s["at"]), float(s.get("h", 900)), s.get("note", ""),
                          {"keys": list(s.get("keys", []))}))
        for s in self.cfg.get("water", []):
            out.append(Pt(s["id"], "water", s.get("room", ""), _v(s["at"]), float(s.get("h", 300)), s.get("use", ""),
                          {"kind": s.get("kind", "")}))
        for g in self.lights:
            z = g.z if g.z is not None else self.ceiling_h
            if g.path:
                mid = ((g.path[0][0] + g.path[-1][0]) / 2, (g.path[0][1] + g.path[-1][1]) / 2)
                out.append(Pt(g.id, "light", g.room, mid, z, g.name, {"group": g.id, "type": g.type, "linear": True}))
            for pid, x, y in g.points:
                out.append(Pt(pid, "light", g.room, (x, y), z, g.name, {"group": g.id, "type": g.type}))
        return out

    # ------------------------------------------------------------------ доступ
    def room(self, rid):
        return next(r for r in self.rooms if r.id == rid)

    def item(self, iid):
        return next(i for i in self.items if i.id == iid)

    def light(self, gid):
        return next(g for g in self.lights if g.id == gid)

    def material(self, key):
        return self.materials.get(key, {"name": key, "color": "#BBBBBB", "rough": 0.7, "kind": "paint"})

    def by_system(self, system):
        return [p for p in self.points if p.system == system]

    @property
    def area_m2(self):
        return sum(r.area_m2 for r in self.rooms)

    @property
    def bounds(self):
        xs = [p[0] for r in self.rooms for p in r.polygon]
        ys = [p[1] for r in self.rooms for p in r.polygon]
        return min(xs), min(ys), max(xs), max(ys)

    # ------------------------------------------------------------------ стены по стадиям
    def stage_walls(self, stage):
        """stage: 'before' — как сдал застройщик, 'after' — проект."""
        return [w for w in self.walls if stage == "after" or w.state == "existing"]

    def stage_openings(self, stage):
        if stage == "before":
            return [o for o in self.openings if o.state in ("existing", "fill")]
        return [o for o in self.openings if o.state in ("existing", "new")]

    def wall_shape(self, stage="after", walls=None):
        """Сечение стен на плане: стены минус проёмы стадии."""
        walls = self.stage_walls(stage) if walls is None else walls
        ids = {w.id for w in walls}
        solid = unary_union([w.rect() for w in walls]) if walls else Polygon()
        holes = [o.poly(grow=1.0) for o in self.stage_openings(stage) if o.wall.id in ids]
        return solid.difference(unary_union(holes)) if holes else solid

    def wall_pieces(self, stage="after"):
        """Прямоугольники стен между проёмами — для 3D, IFC и расчёта объёмов."""
        out = []
        for w in self.stage_walls(stage):
            cuts = sorted((o.s0, o.s1) for o in self.stage_openings(stage) if o.wall.id == w.id)
            s = 0.0
            for c0, c1 in cuts:
                if c0 - s > 1:
                    out.append((w, s, c0))
                s = c1
            if w.length - s > 1:
                out.append((w, s, w.length))
        return out

    # ------------------------------------------------------------------ где что лежит
    def room_of(self, p):
        for r in self.rooms:
            if r.shape.buffer(60).contains(SPoint(p)):
                return r
        return None

    def sheets_for(self, pt: Pt):
        """На каких листах обязана быть точка. По этому списку идёт сверка."""
        plan = {"socket": "ЭЛ-03", "switch": "ЭЛ-02", "light": "ЭЛ-01", "water": "ВК-01"}[pt.system]
        sheets = [plan]
        if pt.system in ("socket", "switch", "water"):
            sheets.append(self.elev_code(pt.room))
        return sheets

    def elev_code(self, room_id):
        ids = [r.id for r in self.rooms]
        return f"РЗ-{ids.index(room_id) + 1:02d}" if room_id in ids else "РЗ-01"


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def luminance(h):
    """Относительная яркость sRGB-цвета, 0…1."""
    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = hex_rgb(h)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
