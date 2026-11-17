#!/usr/bin/env python3
"""Генерирует packs.json по dist/ и обновляет таблицу в README.md.

Использование: tools/manifest.py [версия] [тег]   (по умолчанию 2026.11 и hd-<версия>)
Число файлов берётся из tar-архива (части склеиваются на лету).
"""
import glob, hashlib, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
VER = sys.argv[1] if len(sys.argv) > 1 else "2026.11"
TAG = sys.argv[2] if len(sys.argv) > 2 else f"hd-{VER}"
BASE = f"https://github.com/petrpopov/kdrport-hd/releases/download/{TAG}"


def sha256(paths):
    h = hashlib.sha256()
    for p in paths:
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    return h.hexdigest()


def count_files(paths):
    cat = subprocess.Popen(["cat", *paths], stdout=subprocess.PIPE)
    tar = subprocess.run(["tar", "--zstd", "-tf", "-"], stdin=cat.stdout, capture_output=True, text=True, check=True)
    return sum(1 for l in tar.stdout.splitlines() if l and not l.endswith("/"))


packs = []
for game in ("kdr", "pc18", "vz"):
    name = f"kdrport-hd-{game}-{VER}.tar.zst"
    files = [os.path.join(DIST, name)] if os.path.exists(os.path.join(DIST, name)) else \
        sorted(glob.glob(os.path.join(DIST, name + "-part*")))
    if not files:
        continue
    entry = {
        "game": game,
        "file": os.path.basename(files[0]) if len(files) == 1 else name,
        "url": f"{BASE}/{os.path.basename(files[0])}",
        "sha256": sha256(files),
        "size": sum(os.path.getsize(p) for p in files),
        "files": count_files(files),
    }
    if len(files) > 1:
        entry["parts"] = [
            {"file": os.path.basename(p), "url": f"{BASE}/{os.path.basename(p)}",
             "sha256": sha256([p]), "size": os.path.getsize(p)} for p in files]
        del entry["url"]
    packs.append(entry)

with open(os.path.join(ROOT, "packs.json"), "w") as f:
    json.dump({"version": VER, "packs": packs}, f, indent=2, ensure_ascii=False)
    f.write("\n")

rows = ["| Игра | Файл | Размер | Файлов | sha256 |", "|---|---|---|---|---|"]
for p in packs:
    rows.append(f"| {p['game']} | {p['file']} | {p['size'] / 2**20:.0f} МиБ | {p['files']} | `{p['sha256'][:16]}…` |")
table = "\n".join(rows)

readme = os.path.join(ROOT, "README.md")
text = open(readme, encoding="utf-8").read()
text = re.sub(r"(<!-- packs:begin -->\n).*?(\n<!-- packs:end -->)", lambda m: m.group(1) + table + m.group(2), text, flags=re.S)
open(readme, "w", encoding="utf-8").write(text)
print(table)
