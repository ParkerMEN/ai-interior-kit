#!/usr/bin/env python3
"""Проверка перед публикацией: личные данные, секреты, большие и чужие файлы.

    python tools/audit.py [--deny слова.txt] [--max-mb 20]

Смотрит все файлы, которые отслеживает git, в том числе двоичные: PDF, DXF, картинки, модели.
--deny — ваш личный список запрещённых слов, по одному в строке: адрес, название дома,
номер квартиры, имена. Сам список в репозиторий не кладите.

Код возврата 0 — чисто, 1 — есть находки.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = {
    "почта": rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}",
    "телефон": rb"\+7[ (-]{0,2}\d{3}[ )-]{0,2}\d{3}[ -]?\d{2}[ -]?\d{2}(?!\d)|(?<![\w.+-])8[ (-]{1,2}\d{3}[ )-]{1,2}\d{3}[ -]\d{2}[ -]\d{2}(?!\d)",
    "домашняя папка": rb"/Users/[A-Za-z0-9._-]+|/home/[A-Za-z0-9._-]+|[A-Z]:\\Users\\[A-Za-z0-9._-]+",
    "токен": rb"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|sk-[A-Za-z0-9_-]{24,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}"
             rb"|AIza[0-9A-Za-z_-]{35}|-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "ссылка Telegram": rb"t\.me/[A-Za-z0-9_+]+",
}
ALLOW = {  # то, что в этом репозитории указано намеренно
    "почта": [rb"^noreply@", rb"@users\.noreply\.github\.com$", rb"^git@github\.com$"],
    "ссылка Telegram": [rb"^t\.me/romarayt$"],
    "домашняя папка": [],
}
FORBIDDEN_NAMES = ("auth.json", ".env", "credentials.json", "id_rsa", "cookies.txt")
BINARY = (".png", ".jpg", ".jpeg", ".gif", ".glb", ".ttf", ".pdf", ".ifc")
FOREIGN = (".srt", ".vtt", ".mp4", ".mov", ".mkv", ".mp3", ".wav", ".hdr", ".exr", ".otf")


def tracked():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True).stdout
    return [ROOT / p.decode("utf-8") for p in out.split(b"\0") if p]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--deny")
    ap.add_argument("--max-mb", type=float, default=20.0)
    a = ap.parse_args(argv)
    deny = []
    if a.deny:
        deny = [w.strip() for w in Path(a.deny).read_text(encoding="utf-8").splitlines() if w.strip() and not w.startswith("#")]
    files = tracked()
    found, big, kinds = [], [], {}
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        kinds[f.suffix.lower() or f.name] = kinds.get(f.suffix.lower() or f.name, 0) + 1
        size = f.stat().st_size
        if size > a.max_mb * 1e6:
            big.append((rel, round(size / 1e6, 1)))
        if f.name in FORBIDDEN_NAMES:
            found.append((rel, "файл с секретами", f.name))
        if f.suffix.lower() in FOREIGN:
            found.append((rel, "чужой или тяжёлый тип файла", f.suffix))
        data = f.read_bytes()
        if rel == "tools/audit.py":
            continue
        binary = f.suffix.lower() in BINARY
        for name, rx in RULES.items():
            if binary and name != "домашняя папка":
                continue            # в сжатых данных случайные байты похожи на почту; пути и запрещённые слова ищем везде
            for m in re.finditer(rx, data):
                hit = m.group(0)
                if any(re.search(ok, hit) for ok in ALLOW.get(name, [])):
                    continue
                if name == "почта" and (f.suffix in (".js", ".ttf", ".txt") or "LICENSE" in f.name):
                    continue        # адреса авторов в сторонних библиотеках и лицензиях
                found.append((rel, name, hit.decode("utf-8", "replace")[:60]))
        low = data.lower()
        for w in deny:
            for enc in ("utf-8", "utf-16-le", "utf-16-be"):
                if w.lower().encode(enc) in low:
                    found.append((rel, "запрещённое слово", w))
                    break
    print(f"Файлов: {len(files)} · вес: {sum(f.stat().st_size for f in files) / 1e6:.1f} МБ")
    print("Типы:", ", ".join(f"{k} — {v}" for k, v in sorted(kinds.items(), key=lambda kv: -kv[1])))
    print(f"Больше {a.max_mb:g} МБ:", big or "нет")
    print(f"Запрещённых слов в списке: {len(deny)}")
    if found:
        print(f"НАХОДКИ: {len(found)}")
        seen = {}
        for rel, name, hit in found:
            seen.setdefault((rel, name), []).append(hit)
        for (rel, name), hits in list(seen.items())[:60]:
            print(f"  {rel}: {name} × {len(hits)}: {', '.join(sorted(set(hits))[:4])}")
    else:
        print("Находок нет.")
    return 1 if found or big else 0


if __name__ == "__main__":
    sys.exit(main())
