#!/usr/bin/env python3
"""Build standalone zstd layers, per-game object maps and the download catalog."""
import argparse
from collections import defaultdict
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GAMES = ('kdr', 'pc18', 'vz')
REPO = 'https://github.com/petrpopov/kdrport-hd/releases/download'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def collect(roots):
    objects, maps = {}, {}
    owners = defaultdict(set)
    for game, root in roots.items():
        rows = {}
        for line in (root / 'hd_manifest.txt').read_text().splitlines():
            if line == f'# {game}':
                continue
            crc, logical, *ref = line.split('\t')
            if (not re.fullmatch('[a-fA-F0-9]{8}', crc) or logical in rows
                    or any(p in ('', '.', '..') for p in logical.split('/'))
                    or '\\' in logical or ':' in logical or logical != logical.lower()
                    or not logical.endswith(('.bik', '.tga'))):
                raise ValueError(f'{game}: {line}')
            hd = Path(logical)
            if hd.suffix == '.bik':
                hd = hd.with_suffix('.mkv')
            if ref:
                if len(ref) != 1 or not re.fullmatch('[0-9a-f]{64}', ref[0]):
                    raise ValueError(line)
                hd = Path('objects') / (ref[0] + hd.suffix)
            path = root / hd
            sha = digest(path)
            if ref and sha != ref[0]:
                raise ValueError(f'Corrupt object: {path}')
            key = sha + hd.suffix
            objects.setdefault(key, path)
            owners[key].add(game)
            rows[logical] = f'{crc}\t{logical}\t{sha}\n'
        if not rows:
            raise ValueError(f'Empty manifest: {root}')
        maps[game] = ''.join(rows[k] for k in sorted(rows)).encode()
    layers = defaultdict(dict)
    for key, path in sorted(objects.items()):
        group = tuple(g for g in roots if g in owners[key])
        layers[group]['objects/' + key] = path
    for game, data in maps.items():
        layers[(game,)]['hd_manifest.txt'] = f'# {game}\n'.encode() + data
    return layers, maps


def compress(path, files):
    with path.open('wb') as out, subprocess.Popen(
            ['zstd', '-q', '-19', '-T0', '-c'], stdin=subprocess.PIPE, stdout=out) as proc:
        with proc.stdin, tarfile.open(fileobj=proc.stdin, mode='w|') as tar:
            for name, src in files.items():
                entry = tarfile.TarInfo(name)
                entry.size = len(src) if isinstance(src, bytes) else src.stat().st_size
                with io.BytesIO(src) if isinstance(src, bytes) else src.open('rb') as data:
                    tar.addfile(entry, data)
        if proc.wait():
            raise RuntimeError(f'zstd: {path}')
    if path.stat().st_size >= 2**31:
        raise ValueError(f'Layer exceeds GitHub limit: {path}')


def build(roots, version, tag, dist):
    layers, maps = collect(roots)
    catalog = []
    sums = []
    for group, files in sorted(layers.items()):
        name = '-'.join(group)
        path = dist / f'kdrport-hd-{name}-{version}.tar.zst'
        compress(path, files)
        sha = digest(path)
        print(path.name, len(files), path.stat().st_size, flush=True)
        sums.append(f'{sha}  {path.name}\n')
        catalog.append((group, len(files), dict(file=path.name, url=f'{REPO}/{tag}/{path.name}',
                                              sha256=sha, size=path.stat().st_size)))
    packs = []
    for game, data in maps.items():
        parts = [(count, part) for group, count, part in catalog if game in group]
        packs.append(dict(game=game, version=version, file=f'{game}-{version}',
                          files=sum(n for n, _ in parts), resources=data.count(b'\n'),
                          layers=[part for _, part in parts]))
    (dist / 'SHA256SUMS').write_text(''.join(sums))
    return dict(version=version, packs=packs), maps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version')
    parser.add_argument('--tag')
    args = parser.parse_args()
    tag = args.tag or 'hd-' + args.version
    if not re.fullmatch(r'\d+(\.\d+)+', args.version) or not re.fullmatch(r'[\w.-]+', tag):
        parser.error('Invalid version or tag')
    roots = {g: Path(os.environ['SRC_' + g]) / g for g in GAMES}
    dist = ROOT / 'dist'
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dist) as temp:
        catalog, maps = build(roots, args.version, tag, Path(temp))
        for path in Path(temp).iterdir():
            path.replace(dist / path.name)
    (ROOT / 'manifests').mkdir(exist_ok=True)
    for game, data in maps.items():
        (ROOT / 'manifests' / (game + '.tsv')).write_bytes(data)
    (ROOT / 'packs.json').write_text(json.dumps(catalog, indent=2) + '\n')


if __name__ == '__main__':
    main()
