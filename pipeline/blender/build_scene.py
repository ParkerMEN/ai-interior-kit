"""Собрать сцену Blender из scene.json и сохранить .blend.

    blender -b --python pipeline/blender/build_scene.py -- <out>/scene.json [--blend <out>/scene.blend]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # noqa: E402

import kit  # noqa: E402

args = kit.argv_after_dashes()
src = Path(args[0]).resolve()
blend = Path(args[args.index("--blend") + 1]).resolve() if "--blend" in args else src.parent / "scene.blend"
S = kit.build_all(src)
kit.setup_cycles()
kit.apply_mode("day")
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
print("SCENE", blend, "objects", len(bpy.data.objects), "lights", sum(o.type == "LIGHT" for o in bpy.data.objects), flush=True)
