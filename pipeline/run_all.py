#!/usr/bin/env python3
"""Весь конвейер одной командой: листы → IFC → сцена → рендеры → 3D в браузере → проверки.

    python pipeline/run_all.py examples/sample-apartment/apartment.yaml [--quick] [--skip-3d]

Каждая команда и её время записываются в out/qa/run_log.json: по этому журналу видно,
что и за сколько прогналось на вашей машине.

Что нужно: Python с пакетами из requirements.txt. Для 3D — Blender 4.2+ (проверено на 5.3),
для проверки 3D-просмотра — Node 22+ и Chrome. Чего нет — тот шаг будет пропущен с пометкой.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def find_blender():
    for c in (os.environ.get("BLENDER"), shutil.which("blender"), "/Applications/Blender.app/Contents/MacOS/Blender",
              r"C:\Program Files\Blender Foundation\Blender\blender.exe"):
        if c and Path(c).exists():
            return c
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("config")
    ap.add_argument("--quick", action="store_true", help="черновое качество: быстрее, шумнее")
    ap.add_argument("--skip-3d", action="store_true", help="только листы, ведомости и IFC")
    ap.add_argument("--samples", default=None, help="сэмплы рендера Cycles")
    ap.add_argument("--res", default=None, help="размер рендера, например 1920x1200")
    a = ap.parse_args(argv)
    cfg = Path(a.config).resolve()
    out = cfg.parent / "out"
    py = sys.executable
    log = []

    def run(name, cmd, optional=False):
        shown = " ".join(_rel(str(c)) for c in cmd)
        print(f"\n▶ {name}\n  {shown}", flush=True)
        t = time.time()
        p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
        sec = round(time.time() - t, 1)
        tail = [ln for ln in (p.stdout + p.stderr).splitlines() if ln.strip()
                and not ln.startswith(("Blender ", "Read blend", "Fra:", "Saved:", " Time:", "Info:", "Warning:"))][-4:]
        for ln in tail:
            print("  " + ln[:300])
        ok = p.returncode == 0
        log.append({"step": name, "command": shown, "seconds": sec, "ok": ok, "optional": optional})
        print(f"  {'готово' if ok else 'НЕ ПРОШЛО'}: {sec} с", flush=True)
        return ok

    def skip(name, why):
        print(f"\n▷ {name}: пропущено — {why}")
        log.append({"step": name, "command": "", "seconds": 0, "ok": None, "skipped": why})

    def _rel(s):
        for base in (str(cfg.parent.parent.parent) + os.sep, str(Path.cwd()) + os.sep):
            if s.startswith(base):
                return s[len(base):]
        return {py: "python", str(blender): "blender"}.get(s, s) if s in (py, str(blender)) else s

    blender = None if a.skip_3d else find_blender()
    t0 = time.time()
    run("Листы, ведомости, IFC, сцена", [py, ROOT / "build.py", cfg])
    if a.skip_3d:
        skip("3D", "запрошено --skip-3d")
    elif not blender:
        skip("3D", "Blender не найден: поставьте его или задайте переменную BLENDER")
    else:
        b = [blender, "-b"]
        scene = out / "scene.blend"
        run("Сцена Blender", b + ["--python", ROOT / "blender" / "build_scene.py", "--", out / "scene.json"])
        samples = a.samples or ("32" if a.quick else "96")
        res = a.res or ("960x600" if a.quick else "1600x1000")
        run("Рендеры Cycles", b + [scene, "--python", ROOT / "blender" / "render.py", "--", "--out", out / "renders",
                                   "--samples", samples, "--res", res])
        strip_metadata(out / "renders")
        run("Лучевая проверка камер", b + [scene, "--python", ROOT / "blender" / "raycheck.py", "--", "--out", out / "qa" / "raycheck.json"])
        run("Запекание света и 3D для браузера", b + [scene, "--python", ROOT / "blender" / "bake_web.py", "--", "--out", out / "web"]
            + (["--quick"] if a.quick else []))
        node, chrome = shutil.which("node"), True
        if node:
            run("Проверка 3D в Chrome", [node, ROOT / "web" / "qa_web.mjs", out / "web", out / "qa"], optional=True)
        else:
            skip("Проверка 3D в Chrome", "нет Node.js")
        dirs = [d for d in (out / "renders", out / "qa" / "web") if d.exists() and any(d.glob("*.png"))]
        if dirs:
            run("Доля чёрного в кадрах", [py, ROOT / "qa_black.py", *dirs, "--out", out / "qa" / "black.json"])
        run("Листы заново: с визуализациями", [py, ROOT / "build.py", cfg])
    total = round(time.time() - t0, 1)
    info = {"date": time.strftime("%Y-%m-%d"), "machine": f"{platform.system()} {platform.machine()}, {os.cpu_count()} ядер",
            "python": platform.python_version(), "blender": _blender_version(blender), "quick": a.quick,
            "seconds": total, "ok": all(s["ok"] is not False for s in log), "steps": log}
    (out / "qa").mkdir(parents=True, exist_ok=True)
    (out / "qa" / "run_log.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nИтог: {'всё прошло' if info['ok'] else 'есть ошибки'}, {total} с. Журнал: {_rel(str(out / 'qa' / 'run_log.json'))}")
    return 0 if info["ok"] else 1


def strip_metadata(folder):
    """Пересохранить PNG без метаданных: в них может оказаться путь к папке пользователя."""
    from PIL import Image
    for p in Path(folder).glob("*.png"):
        with Image.open(p) as im:
            clean = Image.new(im.mode, im.size)
            clean.putdata(list(im.getdata()))
        clean.save(p, "PNG", optimize=True)


def _blender_version(blender):
    if not blender:
        return None
    try:
        return subprocess.run([blender, "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    except Exception:
        return "?"


if __name__ == "__main__":
    raise SystemExit(main())
