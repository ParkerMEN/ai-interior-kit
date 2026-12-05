"""Рендер точек обзора в Cycles.

    blender -b <out>/scene.blend --python pipeline/blender/render.py -- --out <out>/renders
            [--views V01,V02] [--samples 64] [--res 1280x800] [--mode day|evening]

Черновое качество — 64 сэмпла и 1280 × 800. Для чистовых кадров: --samples 512 --res 2560x1600.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # noqa: E402

import kit  # noqa: E402

args = kit.argv_after_dashes()


def arg(k, d=None):
    return args[args.index(k) + 1] if k in args else d


out = Path(arg("--out", str(Path(bpy.data.filepath).parent / "renders"))).resolve()
out.mkdir(parents=True, exist_ok=True)
rx, ry = (int(v) for v in arg("--res", "1280x800").split("x"))
device = kit.setup_cycles(int(arg("--samples", "64")), (rx, ry))
cams = sorted((o for o in bpy.data.objects if o.type == "CAMERA"), key=lambda o: o.name)
want = arg("--views")
if want and want != "all":
    cams = [c for c in cams if c.name in want.split(",")]
log = []
for cam in cams:
    mode = arg("--mode") or cam.get("kit_mode", "day")
    kit.apply_mode(mode)
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out / f"{cam.name}.png")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    log.append({"view": cam.name, "title": cam.get("kit_title", ""), "mode": mode, "seconds": round(time.time() - t, 1),
                "file": f"{cam.name}.png"})
    print("RENDER", log[-1], flush=True)
info = {"device": device, "samples": bpy.context.scene.cycles.samples, "resolution": [rx, ry], "views": log,
        "seconds": round(sum(v["seconds"] for v in log), 1)}
(out / "renders.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
