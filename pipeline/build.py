#!/usr/bin/env python3
"""Сборка комплекта из одного файла квартиры.

    python pipeline/build.py examples/sample-apartment/apartment.yaml

Что получается в папке out/ рядом с конфигом:
    cad/*.dxf            редактируемые листы, 1:1 в мм
    pdf/sheets/*.pdf     те же листы в PDF
    pdf/<код>_комплект.pdf  один файл для прораба с закладками и поиском по номерам точек
    registers/*.csv      ведомости
    ifc/<код>.ifc        модель IFC4
    scene.json           сцена для Blender и браузера
    qa/*.json            проверки
    manifest.json        список файлов с контрольными суммами
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aikit import elev, ifc, plans, qa, scene, tables  # noqa: E402
from aikit.model import Apartment  # noqa: E402
from aikit.sheet import Book  # noqa: E402

ORDER = ["ОБ", "ВИЗ", "АР", "ЭЛ", "ВК", "РЗ", "УЗ", "ВД"]


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(header)
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Собрать комплект чертежей, ведомостей, IFC и сцену.")
    ap.add_argument("config", help="путь к apartment.yaml")
    ap.add_argument("--out", help="папка результата; по умолчанию out/ рядом с конфигом")
    ap.add_argument("--no-ifc", action="store_true", help="не собирать IFC")
    a = ap.parse_args(argv)
    t0 = time.time()
    steps = []

    def step(name, fn):
        t = time.time()
        res = fn()
        steps.append({"step": name, "seconds": round(time.time() - t, 2)})
        print(f"  {name}: {steps[-1]['seconds']} с", flush=True)
        return res

    cfg = Path(a.config).resolve()
    out = Path(a.out).resolve() if a.out else cfg.parent / "out"
    apt = Apartment.load(cfg)
    code = apt.meta.get("code", "APT")
    print(f"{apt.meta.get('name')}: {apt.area_m2:.1f} м², помещений {len(apt.rooms)}, точек {len(apt.points)}")
    for sub in ("cad", "pdf/sheets"):
        d = out / sub
        if d.exists():
            for p in d.glob("*"):
                if p.is_file():
                    p.unlink()
    book = Book(apt, out)
    checks = step("проверки по конфигу", lambda: qa.pre(apt))

    def sheets():
        tables.sheet_title(book, checks)
        tables.sheet_general(book)
        tables.sheets_viz(book)
        for fn in plans.ALL:
            fn(book)
        elev.sheets(book)
        tables.sheet_washer(book, checks)
        tables.sheet_rooms(book, checks)
        _, pts = tables.sheets_points(book)
        _, lights = tables.sheet_lights(book)
        _, items = tables.sheet_items(book)
        return pts, lights, items
    pts, lights, items = step("листы DXF и PDF", sheets)

    def registers():
        reg = out / "registers"
        write_csv(reg / "points.csv", ["id", "system", "room", "x_mm", "y_mm", "h_mm", "purpose", "sheets"], pts)
        write_csv(reg / "lights.csv", ["group", "name", "room", "type", "qty", "flux_each", "flux_group_lm", "cct_k", "switch", "ids"], lights)
        write_csv(reg / "items.csv", ["id", "name", "room", "w_mm", "d_mm", "h_mm", "z_mm", "material"], items)
        write_csv(reg / "rooms.csv", ["id", "name", "area_m2", "perimeter_m", "floor", "walls"],
                  [[r.id, r.name, f"{r.area_m2:.2f}", f"{r.perimeter_m:.2f}", apt.material(r.floor)["name"],
                    apt.material(r.walls)["name"]] for r in apt.rooms])
        write_csv(reg / "gates.csv", ["id", "title", "need", "who", "blocks"],
                  [[g["id"], g["title"], g["need"], g["who"], g["blocks"]] for g in apt.gates])
    step("ведомости CSV", registers)

    ifc_info = None
    if not a.no_ifc:
        (out / "ifc").mkdir(parents=True, exist_ok=True)
        ifc_info = step("IFC", lambda: ifc.export(apt, out / "ifc" / f"{code}.ifc"))
    step("сцена scene.json", lambda: qa.write(out / "scene.json", scene.build(apt)))

    def finish():
        checks["crosscheck"] = qa.crosscheck(book)
        checks["ok"] = all(v["ok"] for k, v in checks.items() if isinstance(v, dict))
        tables.sheet_checks(book, checks)
        tables.sheet_toc(book, ORDER)
        return book.merge(ORDER, f"{code}_комплект.pdf")
    full = step("сверка номеров, состав и общий PDF", finish)

    import pymupdf
    with pymupdf.open(full) as d:
        pages, toc = len(d), len(d.get_toc())
    qa.write(out / "qa" / "checks.json", checks)
    build = {"config": cfg.name, "sheets": len(book.sheets), "dxf_files": len(list((out / "cad").glob("*.dxf"))),
             "full_pdf": full.name, "pdf_pages": pages, "pdf_bookmarks": toc, "ifc": ifc_info and
             {**ifc_info, "path": Path(ifc_info["path"]).name}, "checks_ok": checks["ok"], "steps": steps,
             "seconds": round(time.time() - t0, 2),
             "sheet_list": [{"code": s["code"], "title": s["title"], "status": s["status"]} for s in book.sheets]}
    qa.write(out / "qa" / "build.json", build)
    qa.write(out / "manifest.json", qa.manifest(out))
    print(f"Готово: {build['sheets']} листов, PDF {pages} стр., проверки {'пройдены' if checks['ok'] else 'НЕ ПРОЙДЕНЫ'}, "
          f"{build['seconds']} с\n  {full}")
    if not checks["ok"]:
        bad = [k for k, v in checks.items() if isinstance(v, dict) and not v["ok"]]
        print("  не пройдено:", ", ".join(bad))
    return 0 if checks["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
