#!/usr/bin/env python3
"""Генерирует packs.json по dist/ и обновляет таблицу в README.md.

Версия своя у каждого пака (packs[].version), тег релиза виден в url. Верхнее "version" —
самая свежая из версий паков (его читают старые kdrport-options, у которых версия одна на все).

Все паки одной версии (выпуск для всех игр):
    tools/manifest.py [версия] [тег]          по умолчанию 2026.11 и hd-<версия>
    tools/manifest.py --version 2027.01 --tag hd-2027.01
Игры, архивов которых нет в dist/, остаются в packs.json как были (с предупреждением).

Один пак (остальные записи не трогаются):
    tools/manifest.py --update vz --tag hd-2027.01 [файл ...]
Файл — архив или его части (dist/kdrport-hd-vz-2027.01.tar.zst или ...-part1, -part2);
без файлов берутся из dist/ по версии. Версия — --version, иначе из имени файла, иначе из тега.

Число файлов берётся из tar-архива (части склеиваются на лету).
"""
import argparse, glob, hashlib, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
MANIFEST = os.path.join(ROOT, "packs.json")
REPO = "https://github.com/petrpopov/kdrport-hd/releases/download"
GAMES = ("kdr", "pc18", "vz")
NAME_RE = re.compile(r"^kdrport-hd-(?P<game>[a-z0-9]+)-(?P<ver>.+?)\.tar\.zst(-part\d+)?$")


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


def version_key(ver):
    """Сравнение версий как в kdrport-options: по частям через точку, числа как числа."""
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in ver.strip().split(".")]


def part_number(path):
    m = re.search(r"-part(\d+)$", path)
    return int(m.group(1)) if m else 0


def dist_files(game, ver):
    name = f"kdrport-hd-{game}-{ver}.tar.zst"
    single = os.path.join(DIST, name)
    if os.path.exists(single):
        return [single]
    return sorted(glob.glob(os.path.join(DIST, name + "-part*")), key=part_number)


def make_entry(game, ver, tag, files):
    base = f"{REPO}/{tag}"
    name = f"kdrport-hd-{game}-{ver}.tar.zst"
    entry = {
        "game": game,
        "version": ver,
        "file": os.path.basename(files[0]) if len(files) == 1 else name,
        "url": f"{base}/{os.path.basename(files[0])}",
        "sha256": sha256(files),
        "size": sum(os.path.getsize(p) for p in files),
        "files": count_files(files),
    }
    if len(files) > 1:
        entry["parts"] = [
            {"file": os.path.basename(p), "url": f"{base}/{os.path.basename(p)}",
             "sha256": sha256([p]), "size": os.path.getsize(p)} for p in files]
        del entry["url"]
    return entry


def load_packs():
    if not os.path.exists(MANIFEST):
        return {}
    with open(MANIFEST, encoding="utf-8") as f:
        data = json.load(f)
    top = data.get("version", "")
    packs = {}
    for p in data.get("packs", []):
        if not p.get("version"):  # старый манифест: версия пака — верхняя
            p = {"game": p["game"], "version": top, **{k: v for k, v in p.items() if k != "game"}}
        packs[p["game"]] = p
    return packs


def ordered(packs):
    known = [packs[g] for g in GAMES if g in packs]
    return known + [p for g, p in sorted(packs.items()) if g not in GAMES]


def tag_of(pack):
    url = pack.get("url") or (pack.get("parts") or [{}])[0].get("url", "")
    m = re.search(r"/releases/download/([^/]+)/", url)
    return m.group(1) if m else "?"


def write(packs):
    packs = ordered(packs)
    if not packs:
        sys.exit("нет ни одного пака")
    top = max((p["version"] for p in packs), key=version_key)
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump({"version": top, "packs": packs}, f, indent=2, ensure_ascii=False)
        f.write("\n")

    rows = ["| Игра | Версия | Релиз | Файл | Размер | Файлов | sha256 |", "|---|---|---|---|---|---|---|"]
    for p in packs:
        rows.append(f"| {p['game']} | {p['version']} | `{tag_of(p)}` | {p['file']} | "
                    f"{p['size'] / 2**20:.0f} МиБ | {p['files']} | `{p['sha256'][:16]}…` |")
    table = "\n".join(rows)
    readme = os.path.join(ROOT, "README.md")
    with open(readme, encoding="utf-8") as f:
        text = f.read()
    text = re.sub(r"(<!-- packs:begin -->\n).*?(\n<!-- packs:end -->)",
                  lambda m: m.group(1) + table + m.group(2), text, flags=re.S)
    with open(readme, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"packs.json: version {top}")
    print(table)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("args", nargs="*", help="без --update: [версия] [тег]; с --update: файлы пака")
    ap.add_argument("--update", metavar="GAME", help="обновить только пак этой игры")
    ap.add_argument("--version", dest="ver", help="версия пака(ов)")
    ap.add_argument("--tag", help="тег релиза (по умолчанию hd-<версия>)")
    a = ap.parse_args()
    packs = load_packs()

    if a.update:
        game = a.update
        files = [os.path.abspath(p) for p in a.args]
        ver = a.ver
        if not ver and files:
            m = NAME_RE.match(os.path.basename(files[0]))
            if not m or m.group("game") != game:
                sys.exit(f"{files[0]}: имя не kdrport-hd-{game}-<версия>.tar.zst, укажите --version")
            ver = m.group("ver")
        if not ver and a.tag:
            ver = a.tag.removeprefix("hd-")
        if not ver:
            sys.exit("укажите --version, --tag или файл пака")
        files = sorted(files, key=part_number) if files else dist_files(game, ver)
        if not files:
            sys.exit(f"нет архива kdrport-hd-{game}-{ver}.tar.zst в {DIST}")
        for p in files:
            if not os.path.isfile(p):
                sys.exit(f"нет файла {p}")
        packs[game] = make_entry(game, ver, a.tag or f"hd-{ver}", files)
    else:
        ver = a.ver or (a.args[0] if a.args else "2026.11")
        tag = a.tag or (a.args[1] if len(a.args) > 1 else f"hd-{ver}")
        for game in GAMES:
            files = dist_files(game, ver)
            if files:
                packs[game] = make_entry(game, ver, tag, files)
            elif game in packs:
                print(f"{game}: нет в dist/ для {ver}, запись сохранена ({packs[game]['version']})", file=sys.stderr)
            else:
                print(f"{game}: нет в dist/ для {ver}, пропущен", file=sys.stderr)
    write(packs)


if __name__ == "__main__":
    main()
