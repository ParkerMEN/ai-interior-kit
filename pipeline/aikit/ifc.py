"""Экспорт IFC4: стены, проёмы, помещения, мебель и инженерные точки.

Модель простая — выдавленные контуры с высотой — но у каждого элемента есть класс IFC,
имя и свойства. Её открывают Bonsai (Blender), FreeCAD, BIMvision и другие программы.
Единицы — миллиметры, координаты те же, что в DXF.
"""
from __future__ import annotations

from pathlib import Path

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
from ifcopenshell.util.shape_builder import ShapeBuilder

ITEM_CLASS = {
    "bathtub": ("IfcSanitaryTerminal", "BATH"), "toilet": ("IfcSanitaryTerminal", "TOILETPAN"),
    "vanity": ("IfcSanitaryTerminal", "WASHHANDBASIN"), "washer_column": ("IfcElectricAppliance", "WASHINGMACHINE"),
    "tv": ("IfcAudioVisualAppliance", "DISPLAY"), "ac_unit": ("IfcUnitaryEquipment", "SPLITSYSTEM"),
    "kitchen_tall": ("IfcElectricAppliance", "FRIDGE_FREEZER"), "curtain": ("IfcFurnishingElement", None),
    "plant": ("IfcFurnishingElement", None), "rug": ("IfcFurnishingElement", None), "mirror": ("IfcFurnishingElement", None),
    "slat_wall": ("IfcCovering", "CLADDING"),
}
POINT_CLASS = {"socket": ("IfcOutlet", "POWEROUTLET"), "switch": ("IfcSwitchingDevice", "TOGGLESWITCH"),
               "light": ("IfcLightFixture", "POINTSOURCE"), "water": ("IfcBuildingElementProxy", None)}


def export(apt, path):
    f = ifcopenshell.api.project.create_file(version="IFC4")
    proj = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name=apt.meta.get("name", "Квартира"))
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    body = ifcopenshell.api.context.add_context(f, context_type="Model", context_identifier="Body",
                                                target_view="MODEL_VIEW", parent=model)
    site = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="Участок")
    bld = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="Дом")
    sto = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="Этаж")
    ifcopenshell.api.aggregate.assign_object(f, relating_object=proj, products=[site])
    ifcopenshell.api.aggregate.assign_object(f, relating_object=site, products=[bld])
    ifcopenshell.api.aggregate.assign_object(f, relating_object=bld, products=[sto])
    sb = ShapeBuilder(f)
    status = {"Status": apt.meta.get("basis", ""), "Release": apt.meta.get("release", "")}
    H = apt.ceiling_h

    def solid(pts, h, z0=0.0):
        curve = sb.polyline([(float(x), float(y)) for x, y in pts], closed=True)
        return sb.get_representation(body, [sb.extrude(sb.profile(curve), magnitude=float(h), position=(0.0, 0.0, float(z0)))])

    def add(cls, name, pts, h, z0=0.0, predefined=None, props=None, space=False):
        el = ifcopenshell.api.root.create_entity(f, ifc_class=cls, name=name, predefined_type=predefined)
        ifcopenshell.api.geometry.assign_representation(f, product=el, representation=solid(pts, h, z0))
        if space:
            ifcopenshell.api.aggregate.assign_object(f, relating_object=sto, products=[el])
        else:
            ifcopenshell.api.spatial.assign_container(f, relating_structure=sto, products=[el])
        ps = ifcopenshell.api.pset.add_pset(f, product=el, name="Kit_Common")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={**status, **(props or {})})
        return el

    def ring(poly):
        return list(poly.exterior.coords)[:-1]

    for w, s0, s1 in apt.wall_pieces("after"):
        add("IfcWall", f"{w.id} · {'наружная' if w.kind == 'outer' else 'перегородка'}", ring(w.rect(s0, s1)), H,
            predefined="SOLIDWALL" if w.kind == "outer" else "PARTITIONING",
            props={"Thickness_mm": w.t, "State": w.state})
    for o in apt.stage_openings("after"):
        pts = ring(o.poly())
        top = o.sill + o.height
        if H - top > 1:
            add("IfcWall", f"{o.id} · над проёмом", pts, H - top, z0=top, props={"State": o.wall.state})
        if o.sill > 1:
            add("IfcWall", f"{o.id} · под окном", pts, o.sill, props={"State": o.wall.state})
        if o.type == "window":
            add("IfcWindow", f"{o.id} · {o.name}", pts, o.height, z0=o.sill, props={"Width_mm": o.width, "Sill_mm": o.sill})
        elif o.type == "door":
            add("IfcDoor", f"{o.id} · {o.name}", pts, o.height, props={"Width_mm": o.width, "State": o.state})
    for r in apt.rooms:
        add("IfcSpace", r.name, r.polygon, H, predefined="INTERNAL", space=True,
            props={"Area_m2": round(r.area_m2, 2), "Floor": apt.material(r.floor)["name"], "Walls": apt.material(r.walls)["name"]})
    for it in apt.items:
        cls, pre = ITEM_CLASS.get(it.kind, ("IfcFurniture", None))
        add(cls, f"{it.id} · {it.name}", it.footprint, it.size[2], z0=it.z, predefined=pre,
            props={"Kind": it.kind, "Size_mm": " × ".join(f"{v:.0f}" for v in it.size),
                   "Material": apt.material(it.material)["name"]})
    for p in apt.points:
        cls, pre = POINT_CLASS[p.system]
        x, y = p.at
        z = min(p.h, H - 40)
        add(cls, p.id, [(x - 40, y - 40), (x + 40, y - 40), (x + 40, y + 40), (x - 40, y + 40)], 40, z0=z, predefined=pre,
            props={"System": p.system, "Height_mm": p.h, "Purpose": p.label, "Sheets": ", ".join(apt.sheets_for(p)),
                   **{k: (", ".join(v) if isinstance(v, list) else v) for k, v in p.extra.items()}})
    try:        # в заголовок попадает местное время с часовым поясом: оставляем только дату выпуска
        f.header.file_name.time_stamp = f"{apt.meta.get('date', '2000-01-01')}T00:00:00"
        f.header.file_name.name = Path(path).name
    except Exception:
        pass
    f.write(str(path))
    chk = ifcopenshell.open(str(path))
    counts = {}
    for cls in ("IfcWall", "IfcDoor", "IfcWindow", "IfcSpace", "IfcFurniture", "IfcSanitaryTerminal", "IfcOutlet",
                "IfcSwitchingDevice", "IfcLightFixture"):
        counts[cls] = len(chk.by_type(cls))
    return {"path": str(path), "schema": chk.schema, "products": len(chk.by_type("IfcProduct")), "counts": counts}
