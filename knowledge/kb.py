#!/usr/bin/env python3
"""База знаний проекта квартиры: проверка страниц, проекции реестров, заготовки источников.

    python knowledge/kb.py lint                 проверить вики и реестры
    python knowledge/kb.py sync-registers       пересобрать Markdown-проекции из registers/*.csv
    python knowledge/kb.py new-source --url <ссылка на ролик> --author "Имя" --title "Название"
    python knowledge/kb.py ingest-youtube <ссылка>   скачать субтитры в _raw/ и сделать заготовку источника

Правило базы: чужие расшифровки и кадры живут только в _raw/ на вашем компьютере (папка в .gitignore).
В вики попадает пересказ своими словами со ссылкой на ролик и таймкодом.

Нужна только стандартная библиотека Python. Для ingest-youtube — программа yt-dlp.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIKI = ROOT / "knowledge"
REG = ROOT / "registers"
RAW = ROOT / "_raw"
PROJ = WIKI / "registers"
TODAY = dt.date.today().isoformat()

REQUIRED = ["type", "title", "status", "created", "updated", "category", "sources", "confidence"]
PAGE_STATUS = {"current", "developing", "blocked", "staging", "excluded", "superseded", "archived"}
CONFIDENCE = {"high", "medium", "low", "mixed", "not_assessed"}
NO_SOURCES_SECTION = {"home", "hot", "log", "template", "source", "meta", "requirement_projection", "decision_projection",
                      "conflict_projection"}
CLAIM_MARKS = ("**Позиция автора:**",)
REGISTERS = {
    "requirements": {"file": "requirements.csv", "title": "Требования", "type": "requirement_projection", "prefix": "REQ-",
                     "status": {"confirmed", "proposed", "superseded"}},
    "decisions": {"file": "decisions.csv", "title": "Решения", "type": "decision_projection", "prefix": "DEC-",
                  "status": {"approved", "proposed", "superseded"}},
    "conflicts": {"file": "conflicts.csv", "title": "Конфликты", "type": "conflict_projection", "prefix": "CON-",
                  "status": {"open", "resolved"}},
}


# ---------------------------------------------------------------------------- чтение
def pages():
    return sorted(WIKI.rglob("*.md"))


def frontmatter(text):
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    meta = {}
    for line in text[3:end].splitlines():
        if ":" in line and not line.startswith((" ", "-")):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    return meta, text[end + 4:]


def read_csv(name):
    path = REG / REGISTERS[name]["file"]
    if not path.exists():
        return [], []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh)
        return rd.fieldnames or [], list(rd)


# ---------------------------------------------------------------------------- проекции реестров
def sync_registers():
    PROJ.mkdir(parents=True, exist_ok=True)
    for name, cfg in REGISTERS.items():
        fields, rows = read_csv(name)
        out = ["---", f'type: "{cfg["type"]}"', f'title: "{cfg["title"]}"', 'status: "current"', f'created: "{TODAY}"',
               f'updated: "{TODAY}"', 'category: ["registers"]', f'sources: ["registers/{cfg["file"]}"]',
               'confidence: "high"', f'canonical_source: "registers/{cfg["file"]}"', f"record_count: {len(rows)}", "---", "",
               f"# {cfg['title']}", "",
               f"Страница собирается командой `python knowledge/kb.py sync-registers` из `registers/{cfg['file']}`. "
               "Руками не править: правка идёт в CSV.", ""]
        for r in rows:
            out += [f"## {r.get('id', '')}", ""]
            out += [f"- **{k}:** {r[k]}" for k in fields if k != "id" and (r.get(k) or "").strip()]
            out.append("")
        (PROJ / f"{cfg['title']}.md").write_text("\n".join(out), encoding="utf-8")
        print(f"{cfg['title']}: {len(rows)} записей")
    return 0


# ---------------------------------------------------------------------------- lint
def lint():
    errors, warnings = [], []
    names, texts = {}, {}
    for p in pages():
        rel = p.relative_to(ROOT).as_posix()
        text = p.read_text(encoding="utf-8")
        texts[p] = text
        if p.stem in names:
            errors.append(f"{rel}: имя страницы повторяет {names[p.stem].relative_to(ROOT).as_posix()}")
        names[p.stem] = p
    for p, text in texts.items():
        rel = p.relative_to(ROOT).as_posix()
        meta, body = frontmatter(text)
        if p.name in ("README.md", "WIKI.md"):
            meta = None
        if meta is not None:
            for k in REQUIRED:
                if k not in meta:
                    errors.append(f"{rel}: нет поля «{k}» в шапке")
            if meta.get("status") and meta["status"] not in PAGE_STATUS:
                errors.append(f"{rel}: статус «{meta['status']}» не из списка")
            if meta.get("confidence") and meta["confidence"] not in CONFIDENCE:
                errors.append(f"{rel}: доверие «{meta['confidence']}» не из списка")
            if meta.get("type") not in NO_SOURCES_SECTION and "## Источники" not in body:
                warnings.append(f"{rel}: нет раздела «## Источники»")
        for target in re.findall(r"!?\[\[([^\]|#]+)", body if meta is not None else text):
            if target.strip() not in names:
                errors.append(f"{rel}: ссылка [[{target}]] никуда не ведёт")
        for m in re.finditer(r"!\[\[[^\]]*(frames?|_raw)[^\]]*\]\]|!\[[^\]]*\]\([^)]*_raw[^)]*\)", text):
            errors.append(f"{rel}: вставлен кадр из чужого материала ({m.group(0)[:40]}…): кадры в вики не кладём")
        for link in re.findall(r"\]\((?!https?://|#|mailto:)([^)]+)\)", text):
            target = (p.parent / link.split("#")[0]).resolve()
            if link.split("#")[0] and not target.exists():
                errors.append(f"{rel}: файл по ссылке «{link}» не найден")
        for line in body.splitlines() if meta is not None else []:
            if any(mark in line for mark in CLAIM_MARKS) and not re.search(r"https?://\S+|\d\d:\d\d:\d\d", line):
                errors.append(f"{rel}: позиция автора без ссылки и таймкода: «{line.strip()[:60]}…»")
    hot = WIKI / "hot.md"
    if hot.exists():
        words = len(frontmatter(hot.read_text(encoding="utf-8"))[1].split())
        if words > 500:
            errors.append(f"knowledge/hot.md: {words} слов, а должно быть не больше 500")
    ids = {}
    for name, cfg in REGISTERS.items():
        fields, rows = read_csv(name)
        if not fields:
            warnings.append(f"registers/{cfg['file']}: файла нет")
            continue
        for i, r in enumerate(rows, 2):
            rid = (r.get("id") or "").strip()
            where = f"registers/{cfg['file']}, строка {i}"
            if not rid.startswith(cfg["prefix"]):
                errors.append(f"{where}: номер «{rid}» должен начинаться с {cfg['prefix']}")
            if rid in ids:
                errors.append(f"{where}: номер {rid} уже есть в {ids[rid]}")
            ids[rid] = where
            if (r.get("status") or "").strip() not in cfg["status"]:
                errors.append(f"{where}: статус «{r.get('status')}» не из списка {sorted(cfg['status'])}")
        for i, r in enumerate(rows, 2):
            old = (r.get("supersedes") or "").strip()
            for one in filter(None, re.split(r"[;,\s]+", old)):
                if one not in ids:
                    errors.append(f"registers/{cfg['file']}, строка {i}: заменяет {one}, а такой записи нет")
        proj = PROJ / f"{cfg['title']}.md"
        if proj.exists():
            meta, _ = frontmatter(proj.read_text(encoding="utf-8"))
            if str(meta.get("record_count", "")) != str(len(rows)):
                errors.append(f"{proj.relative_to(ROOT).as_posix()}: проекция устарела — запустите sync-registers")
        else:
            warnings.append(f"нет проекции «{cfg['title']}»: запустите sync-registers")
    if RAW.exists():
        gi = (ROOT / ".gitignore").read_text(encoding="utf-8") if (ROOT / ".gitignore").exists() else ""
        if "_raw/" not in gi:
            errors.append(".gitignore: папка _raw/ должна быть исключена — в ней чужие расшифровки")
    print(f"Страниц: {len(texts)} · записей в реестрах: {len(ids)}")
    for w in warnings:
        print("  предупреждение:", w)
    for e in errors:
        print("  ОШИБКА:", e)
    print("Итог:", "ошибок нет" if not errors else f"ошибок {len(errors)}", f"· предупреждений {len(warnings)}")
    return 1 if errors else 0


# ---------------------------------------------------------------------------- источники
def video_id(url):
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", url)
    return m.group(1) if m else None


def new_source(url, author, title, segments=None):
    vid = video_id(url) or re.sub(r"\W+", "-", url)[-24:]
    safe = re.sub(r'[\\/:*?"<>|]+', " ", title).strip()[:64] or vid
    path = WIKI / "sources" / f"YT {vid} — {safe}.md"
    if path.exists():
        print("Уже есть:", path.relative_to(ROOT))
        return 0
    rows = segments or ["00:00:00"]
    body = ["---", 'type: "source"', f'title: "{safe}"', 'status: "staging"', f'created: "{TODAY}"', f'updated: "{TODAY}"',
            'category: ["sources"]', "sources: []", 'confidence: "not_assessed"', f'author: "{author}"', f'url: "{url}"',
            f'video_id: "{vid}"', 'evidence_type: "открытый ролик"', "---", "", f"# {safe}", "",
            f"Автор: {author}. Ролик: {url}", "",
            "Граница доказательств: это открытый ролик. Ниже — пересказ своими словами, не цитаты. "
            "Автор не участвовал в проекте и пересказ не проверял.", "", "## Эпизоды", ""]
    for t in rows:
        h, m, s = (int(x) for x in t.split(":"))
        body.append(f"- [{t}]({url}{'&' if '?' in url else '?'}t={h * 3600 + m * 60 + s}s) — что показано и что утверждает автор (пересказ).")
    body += ["", "## Куда разнесено", "", "- страница вики → какое правило добавлено", ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(body), encoding="utf-8")
    print("Создано:", path.relative_to(ROOT))
    return 0


def ingest_youtube(url, lang):
    exe = shutil.which("yt-dlp")
    if not exe:
        print("Нужна программа yt-dlp: https://github.com/yt-dlp/yt-dlp. Поставьте её и повторите.")
        return 1
    vid = video_id(url)
    if not vid:
        print("Не похоже на ссылку YouTube:", url)
        return 1
    dest = RAW / "youtube" / vid
    dest.mkdir(parents=True, exist_ok=True)
    cmd = [exe, "--skip-download", "--write-auto-subs", "--write-subs", "--sub-langs", lang, "--sub-format", "vtt",
           "--print-to-file", "%(title)s\n%(channel)s\n%(duration)s", str(dest / "meta.txt"), "-o", str(dest / "subs"), url]
    if subprocess.run(cmd).returncode != 0:
        print("yt-dlp не справился. Субтитры можно положить вручную в", dest.relative_to(ROOT))
        return 1
    meta = (dest / "meta.txt").read_text(encoding="utf-8").splitlines() if (dest / "meta.txt").exists() else []
    title = meta[0] if meta else vid
    author = meta[1] if len(meta) > 1 else "автор"
    dur = int(float(meta[2])) if len(meta) > 2 and meta[2].replace(".", "").isdigit() else 600
    marks = [f"{t // 3600:02d}:{t % 3600 // 60:02d}:00" for t in range(0, max(dur, 1), 300)]
    print(f"Субтитры лежат в {dest.relative_to(ROOT)} и в репозиторий не попадают.")
    print("Дальше: попросите агента прочитать субтитры и заполнить страницу источника пересказом по эпизодам.")
    return new_source(url, author, title, marks)


def main(argv=None):
    ap = argparse.ArgumentParser(description="База знаний проекта квартиры")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("lint", help="проверить вики и реестры")
    sub.add_parser("sync-registers", help="пересобрать проекции реестров")
    ns = sub.add_parser("new-source", help="заготовка страницы источника")
    ns.add_argument("--url", required=True)
    ns.add_argument("--author", required=True)
    ns.add_argument("--title", required=True)
    ing = sub.add_parser("ingest-youtube", help="скачать субтитры в _raw/ и сделать заготовку")
    ing.add_argument("url")
    ing.add_argument("--lang", default="ru")
    a = ap.parse_args(argv)
    if a.cmd == "lint":
        return lint()
    if a.cmd == "sync-registers":
        return sync_registers()
    if a.cmd == "new-source":
        return new_source(a.url, a.author, a.title)
    return ingest_youtube(a.url, a.lang)


if __name__ == "__main__":
    sys.exit(main())
