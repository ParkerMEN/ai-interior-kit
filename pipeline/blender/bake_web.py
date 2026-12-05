"""Запечь свет и собрать 3D-просмотр для браузера.

    blender -b <out>/scene.blend --python pipeline/blender/bake_web.py -- --out <out>/web
            [--res 2048] [--samples 96] [--quick] [--no-denoise]

Свет считается в Cycles один раз и «запекается» в карты освещения: браузер только показывает
готовый результат, поэтому тени мягкие, а прогулка идёт без тормозов.

Два правила, которые закрыли «чёрные предметы» в исходном кейсе:
  1. каждая карта запекается с двух сторон граней, и на каждую точку берётся более светлая
     сторона: у части панелей нормаль смотрит внутрь, и односторонняя запечка даёт чёрный фасад;
  2. металл, стекло и зеркало на время запечки считаются матовыми: иначе рассеянного света
     на них нет, и в браузере они чёрные.
"""
import ctypes
import json
import math
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import kit  # noqa: E402

args = kit.argv_after_dashes()


def arg(k, d=None):
    return args[args.index(k) + 1] if k in args else d


QUICK = "--quick" in args
blend_dir = Path(bpy.data.filepath).parent
out = Path(arg("--out", str(blend_dir / "web"))).resolve()
assets = out / "assets"
assets.mkdir(parents=True, exist_ok=True)
RES = int(arg("--res", "1024" if QUICK else "2048"))
SAMPLES = int(arg("--samples", "24" if QUICK else "96"))
RANGE = 4.0
LIT = ("arch", "furn", "doors")
# С двух сторон запекаем мебель и двери. У стен, пола и потолка обратная сторона смотрит
# наружу, на небо: взять её — значит засветить потолок.
TWO_SIDED = ("furn", "doors")
S = kit.load(blend_dir / "scene.json")
device = kit.setup_cycles(SAMPLES)
sc = bpy.context.scene
t_all = time.time()


class OIDN:
    """Шумодав OpenImageDenoise, который уже лежит внутри Blender. Вызывается напрямую,
    потому что у запекания нет своего шумодава, а шумная карта света в браузере выглядит как песок."""

    def __init__(self):
        self.ok = False
        root = Path(bpy.app.binary_path).parent
        for c in (root.parent / "Resources" / "lib" / "libOpenImageDenoise.dylib", root / "lib" / "libOpenImageDenoise.so",
                  root / "OpenImageDenoise.dll"):
            if c.exists():
                try:
                    self.lib = ctypes.CDLL(str(c))
                    break
                except OSError:
                    continue
        else:
            print("OIDN: библиотека не найдена, карты света останутся без шумодава", flush=True)
            return
        L = self.lib
        L.oidnNewDevice.restype = ctypes.c_void_p
        L.oidnNewDevice.argtypes = [ctypes.c_int]
        L.oidnCommitDevice.argtypes = [ctypes.c_void_p]
        L.oidnNewFilter.restype = ctypes.c_void_p
        L.oidnNewFilter.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        L.oidnSetSharedFilterImage.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int,
                                               ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t,
                                               ctypes.c_size_t]
        L.oidnSetFilterBool.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_bool]
        L.oidnCommitFilter.argtypes = [ctypes.c_void_p]
        L.oidnExecuteFilter.argtypes = [ctypes.c_void_p]
        L.oidnReleaseFilter.argtypes = [ctypes.c_void_p]
        L.oidnGetDeviceError.restype = ctypes.c_int
        L.oidnGetDeviceError.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_char_p)]
        self.dev = L.oidnNewDevice(1)       # процессор: память общая с numpy
        L.oidnCommitDevice(self.dev)
        self.ok = self._err() == 0

    def _err(self):
        msg = ctypes.c_char_p()
        return self.lib.oidnGetDeviceError(self.dev, ctypes.byref(msg))

    def __call__(self, rgb):
        if not self.ok:
            return rgb
        src = np.ascontiguousarray(rgb, dtype=np.float32)
        dst = np.zeros_like(src)
        H, W, _ = src.shape
        f = self.lib.oidnNewFilter(self.dev, b"RT")
        self.lib.oidnSetSharedFilterImage(f, b"color", src.ctypes.data, 3, W, H, 0, 0, 0)
        self.lib.oidnSetSharedFilterImage(f, b"output", dst.ctypes.data, 3, W, H, 0, 0, 0)
        self.lib.oidnSetFilterBool(f, b"hdr", True)
        self.lib.oidnCommitFilter(f)
        self.lib.oidnExecuteFilter(f)
        err = self._err()
        self.lib.oidnReleaseFilter(f)
        return src if err else np.maximum(dst, 0.0)


denoise = OIDN() if "--no-denoise" not in args else (lambda rgb: rgb)


def objs(group):
    return [o for o in bpy.data.objects if o.type == "MESH" and o.get("kit_group") == group]


def select(obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def flip(obs):
    for o in obs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()


# 1. развёртка под карту освещения: одна общая на группу
for g in LIT:
    obs = objs(g)
    for o in obs:
        if "LM" not in o.data.uv_layers:
            o.data.uv_layers.new(name="LM")
        o.data.uv_layers.active = o.data.uv_layers["LM"]
    select(obs)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0035, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")

# 2. на время запечки: стекло не мешает свету, металл и зеркало считаются матовыми
for o in objs("glass"):
    o.hide_render = True
saved = {}
for m in bpy.data.materials:
    if not m.node_tree:
        continue
    p = next((n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if p is None:
        continue
    saved[m.name] = (p.inputs["Metallic"].default_value, p.inputs["Transmission Weight"].default_value)
    p.inputs["Metallic"].default_value = 0.0
    p.inputs["Transmission Weight"].default_value = 0.0
    node = m.node_tree.nodes.get("KIT_BAKE") or m.node_tree.nodes.new("ShaderNodeTexImage")
    node.name = "KIT_BAKE"

bk = sc.render.bake
bk.use_pass_direct, bk.use_pass_indirect, bk.use_pass_color = True, True, False
bk.margin = 8
bk.use_clear = True
bk.target = "IMAGE_TEXTURES"
bk.use_selected_to_active = False


def bake(obs, res, name):
    img = bpy.data.images.new(name, res, res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    for o in obs:
        for slot in o.material_slots:
            nt = slot.material.node_tree
            node = nt.nodes["KIT_BAKE"]
            node.image = img
            nt.nodes.active = node
    select(obs)
    bpy.ops.object.bake(type="DIFFUSE")
    px = np.empty(res * res * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(res, res, 4)[..., :3]


def save_png(arr, path):
    res = arr.shape[0]
    img = bpy.data.images.new("out", res, res, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    rgba = np.ones((res, res, 4), dtype=np.float32)
    rgba[..., :3] = arr
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


atlases, log = {}, []
for mode in ("day", "evening"):
    md = kit.apply_mode(mode)
    wb = kit.kelvin_rgb(md["wb"])
    gain = np.array([wb[1] / max(wb[0], 1e-4), 1.0, wb[1] / max(wb[2], 1e-4)], dtype=np.float32)
    gain = gain / gain.max() * 1.0
    expo = 2.0 ** md["exposure"]
    for g in LIT:
        obs = objs(g)
        res = RES if g != "doors" else RES // 2
        t = time.time()
        front = bake(obs, res, f"{g}_{mode}_front")
        if g in TWO_SIDED:
            flip(obs)
            back = bake(obs, res, f"{g}_{mode}_back")
            flip(obs)
        else:
            back = front
        light = denoise(np.maximum(front, back)) * gain * expo  # более светлая сторона на каждый тексель
        enc = np.sqrt(np.clip(light / RANGE, 0.0, 1.0))
        name = f"lm_{g}_{mode}.png"
        save_png(enc, assets / name)
        atlases.setdefault(g, {})[mode] = name
        log.append({"atlas": g, "mode": mode, "res": res, "seconds": round(time.time() - t, 1),
                    "back_brighter_share": round(float((back.sum(-1) > front.sum(-1) + 1e-4).mean()), 4)})
        print("BAKE", log[-1], flush=True)

# 3. вернуть материалы и стекло, выгрузить модель
for m in bpy.data.materials:
    if m.name in saved:
        p = next(n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
        p.inputs["Metallic"].default_value, p.inputs["Transmission Weight"].default_value = saved[m.name]
for o in objs("glass"):
    o.hide_render = False
export = [o for o in bpy.data.objects if o.type == "MESH" and o.get("kit_group")]
select(export)
bpy.ops.export_scene.gltf(filepath=str(assets / "scene.glb"), export_format="GLB", use_selection=True, export_apply=True,
                          export_extras=True, export_yup=True, export_cameras=False, export_lights=False,
                          export_texcoords=True, export_normals=True)

emit = {}
for m in bpy.data.materials:
    if m.get("kit_emit"):
        t = m.get("kit_type", "spot")
        emit[m.name] = {"rgb": [round(v, 4) for v in m["kit_emit_rgb"]],
                        "day": max(0.15, kit.MODES["day"].get(t, 1.0)), "evening": max(0.15, kit.MODES["evening"].get(t, 1.0))}
doors = [{"id": o["kit_door"], "node": o.name, "sign": o["kit_door_sign"]} for o in bpy.data.objects if o.get("kit_door")]
viewer = {
    "meta": S["meta"], "ceiling_h": S["ceiling_h"], "bounds": S["bounds"], "glb": "scene.glb", "range": RANGE,
    "atlases": atlases, "materials": {k: {"color": v["color"], "kind": v.get("kind", "paint"), "name": v.get("name", k)}
                                      for k, v in S["materials"].items()},
    "emit": emit, "doors": doors, "openings": [o for o in S["openings"] if o["type"] == "door"],
    "rooms": [{"id": r["id"], "name": r["name"], "center": r["center"]} for r in S["rooms"]],
    "cameras": S["cameras"], "seats": S["seats"], "collide": S["collide"],
    "sky": {"day": ["#dbe7f3", "#9fb9d6"], "evening": ["#1b2230", "#0b0e15"]},
    "bake": {"device": device, "samples": SAMPLES, "res": RES, "seconds": round(time.time() - t_all, 1), "atlases": log},
}
(assets / "viewer.json").write_text(json.dumps(viewer, ensure_ascii=False, indent=1), encoding="utf-8")

# 4. сам просмотрщик кладём рядом: папка web/ самодостаточна
src = Path(__file__).resolve().parents[1] / "web"
for p in src.rglob("*"):
    if p.is_file() and "assets" not in p.relative_to(src).parts and p.suffix != ".mjs":
        dst = out / p.relative_to(src)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
print("WEB", str(out), "bytes", size, "seconds", viewer["bake"]["seconds"], flush=True)
