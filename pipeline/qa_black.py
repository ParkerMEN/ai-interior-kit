#!/usr/bin/env python3
"""Доля чёрного в кадре — проверка «как видит человек».

Считает по готовым картинкам (рендеры или снимки 3D-просмотра), сколько пикселей почти чёрные.
Кадр не проходит, если чёрного больше порога: значит, предмет или стена провалились в темноту.

    python pipeline/qa_black.py <папка с PNG> [ещё папка…] --out <qa>/black.json [--max 0.25]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

NEAR_BLACK = 10      # все три канала не выше этого значения из 255


def share(path):
    a = np.asarray(Image.open(path).convert("RGB"))
    return float((a.max(axis=-1) <= NEAR_BLACK).mean())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max", type=float, default=0.25, dest="limit")
    a = ap.parse_args(argv)
    views = []
    for d in a.dirs:
        for p in sorted(Path(d).glob("*.png")):
            s = share(p)
            views.append({"view": f"{Path(d).name}/{p.name}", "black_share": round(s, 4), "ok": s <= a.limit})
    views.sort(key=lambda v: -v["black_share"])
    res = {"ok": all(v["ok"] for v in views) and bool(views), "how": f"пиксели, где R, G и B не выше {NEAR_BLACK} из 255",
           "limit": a.limit, "views": len(views), "mean": round(sum(v["black_share"] for v in views) / max(1, len(views)), 4),
           "worst": views[:5], "all": views}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("BLACK", json.dumps({k: res[k] for k in ("ok", "views", "mean")}, ensure_ascii=False),
          "худший:", res["worst"][0] if views else None)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
