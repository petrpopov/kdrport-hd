import io
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

from manifest import build, collect, digest, GAMES


class Layers(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            games = {g: root / g for g in GAMES}
            for g, folder in games.items():
                folder.mkdir()
                (folder / 'hd_manifest.txt').write_text(
                    f'12345678\t{g}.bik\n00000001\ta.tga\n00000002\tb.tga\n')
                (folder / (g + '.mkv')).write_bytes(b'film' if g != 'vz' else b'other')
                for name in ['a.tga', 'b.tga']:
                    (folder / name).write_bytes(b'shared')
            catalog, maps = build(games, '1.0', 'hd-1.0', root)
            installed = {}
            seen = set()
            for pack in catalog['packs']:
                g = pack['game']
                folder = installed[g] = root / ('installed-' + g)
                folder.mkdir()
                for layer in pack['layers']:
                    path = root / layer['file']
                    self.assertEqual(digest(path), layer['sha256'])
                    data = subprocess.check_output(['zstd', '-dc', path])
                    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
                        for member in tar:
                            dest = folder / member.name
                            dest.parent.mkdir(exist_ok=True)
                            self.assertFalse(dest.exists())
                            dest.write_bytes(tar.extractfile(member).read())
                            if member.name.startswith('objects/'):
                                seen.add((path, member.name))
                self.assertEqual(len(list((folder / 'objects').iterdir())), 2)
            self.assertEqual(len(seen), 3)
            self.assertEqual(collect(installed)[1], maps)
            next((installed['vz'] / 'objects').iterdir()).write_bytes(b'corrupt')
            with self.assertRaises(ValueError):
                collect(installed)

    def test_bind_release_rejects_stale_asset(self):
        from bind_release import bind
        part = dict(file='layer', size=5, sha256='a' * 64)
        catalog = dict(packs=[dict(layers=[part])])
        asset = dict(name='layer', id=123, size=5, state='uploaded', digest='sha256:' + 'b' * 64)
        with self.assertRaises(ValueError):
            bind(catalog, [asset])
        asset['digest'] = 'sha256:' + part['sha256']
        bind(catalog, [asset])
        self.assertEqual(part['url'], 'https://api.github.com/repos/petrpopov/kdrport-hd/releases/assets/123')
