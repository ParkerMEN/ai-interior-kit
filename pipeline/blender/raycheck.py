"""Лучевая проверка камер: не упирается ли кадр в шкаф или стену.

Через каждый кадр пускается сетка 12 × 8 лучей. Кадр не проходит, если больше четверти
лучей встречают препятствие ближе 35 см.

    blender -b <out>/scene.blend --python pipeline/blender/raycheck.py -- --out <out>/qa/raycheck.json
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import kit  # noqa: E402

args = kit.argv_after_dashes()
path = Path(args[args.index("--out") + 1]) if "--out" in args else Path(bpy.data.filepath).parent / "qa" / "raycheck.json"
sc = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()
views = {}
for cam in sorted((o for o in bpy.data.objects if o.type == "CAMERA"), key=lambda o: o.name):
    tr, br, bl, tl = cam.data.view_frame(scene=sc)
    mw = cam.matrix_world
    origin = mw.translation
    near, hits, dists, n = 0, Counter(), [], 0
    for i in range(12):
        for j in range(8):
            u, v = (i + 0.5) / 12, (j + 0.5) / 8
            p = Vector((bl.x + (br.x - bl.x) * u, bl.y + (tl.y - bl.y) * v, tl.z))
            d = (mw.to_3x3() @ p).normalized()
            ok, loc, _, _, ob, _ = sc.ray_cast(dg, origin, d, distance=60.0)
            n += 1
            if ok:
                dist = (loc - origin).length
                dists.append(dist)
                if dist < 0.35:
                    near += 1
                    hits[ob.name] += 1
    dists.sort()
    views[cam.name] = {"blocked_share": round(near / n, 3), "median_m": round(dists[len(dists) // 2], 2) if dists else None,
                       "near_hits": dict(hits.most_common(4)), "ok": near / n <= 0.25}
res = {"ok": all(v["ok"] for v in views.values()), "rule": "не больше 25 % лучей встречают препятствие ближе 0,35 м",
       "views": views}
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("RAYCHECK", json.dumps(res, ensure_ascii=False), flush=True)
