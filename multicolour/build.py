"""Rebuild the viewer with PASMO 0.5.3+. Only Python's standard library is used."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

try:
    from .player import make_snapshot, compose_ram, initial_attributes
except ImportError:
    from player import make_snapshot, compose_ram, initial_attributes


def symbols(path):
    result = {}
    for line in Path(path).read_text().splitlines():
        match = re.match(r'([A-Za-z_]\w*)\s+EQU\s+0([0-9A-F]+)H', line, re.I)
        if match:
            result[match[1]] = int(match[2], 16)
    return result


def assemble(pasmo, source, work, output):
    subprocess.run([str(pasmo), '--bin', source, output+'.bin', output+'.sym'],
                   cwd=work, check=True)
    return (work/(output+'.bin')).read_bytes(), symbols(work/(output+'.sym'))


def rebuild(pasmo, sources, target):
    with tempfile.TemporaryDirectory(prefix='spectrum-viewer-build-') as directory:
        work = Path(directory)
        for name in ('nirvana_engine.asm', 'viewer.asm'):
            shutil.copyfile(sources/name, work/name)
        engine, engine_symbols = assemble(pasmo, 'nirvana_engine.asm', work, 'engine')
        if (len(engine) != 9055 or engine_symbols['deltas'] != 0xFF01
                or engine_symbols['TOTAL_ROWS'] != 23 or engine_symbols['TILE_IMAGES'] != 48000):
            raise ValueError('Unexpected NIRVANA+ build layout')
        (work/'engine_symbols.inc').write_text(
            f"RACE_RASTER EQU {engine_symbols['race_raster']}\n"
            f"TIMING_PATCH EQU {engine_symbols['delay_128k']-1}\n")
        (work/'target.inc').write_text('TARGET_128 EQU '+str(int(target == '128k'))+'\n')
        viewer, viewer_symbols = assemble(pasmo, 'viewer.asm', work, 'viewer')
        return engine, viewer, engine_symbols, viewer_symbols


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pasmo', default='pasmo', help='Path to PASMO executable')
    parser.add_argument('--target', choices=('48k', '128k'), default=None)
    parser.add_argument('--output', type=Path, default=Path('build'))
    parser.add_argument('--update-assets', action='store_true', help='Maintainer: rebuild bundled JSON')
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    sources = base/'viewer' if (base/'viewer').is_dir() else base
    pasmo = shutil.which(args.pasmo) or str(Path(args.pasmo).resolve())
    manifest = json.loads((base/'manifest.json').read_text()) if (base/'manifest.json').exists() else {}
    target = args.target or manifest.get('target', '48k')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    builds = {}
    compiled = {}
    for model in (('48k', '128k') if args.update_assets else (target,)):
        engine, viewer, engine_map, viewer_map = rebuild(pasmo, sources, model)
        compiled[model] = (engine, viewer)
        builds[model] = {'hex': viewer.hex(), 'sha256': hashlib.sha256(viewer).hexdigest(),
                         'symbols': viewer_map}
        (output/'engine.bin').write_bytes(engine)
        (output/f'viewer_{model}.bin').write_bytes(viewer)
        (output/f'viewer_{model}_symbols.json').write_text(json.dumps(viewer_map, indent=2)+'\n')
    if args.update_assets:
        assets = {'version': 1, 'assembler': 'PASMO 0.5.3',
                  'engine': {'hex': engine.hex(), 'sha256': hashlib.sha256(engine).hexdigest(),
                             'symbols': engine_map}, 'viewers': builds,
                  'source_sha256': {name: hashlib.sha256((sources/name).read_text().encode()).hexdigest()
                                    for name in ('nirvana_engine.asm', 'viewer.asm')}}
        (base/'assets.json').write_text(json.dumps(assets, indent=2)+'\n')
    engine, viewer = compiled[target]
    if (base/'bitmap.bin').exists() and (base/'attributes.bin').exists():
        bitmap = (base/'bitmap.bin').read_bytes()
        attrs = (base/'attributes.bin').read_bytes()
        # Assemble the provided minimal example and check the documented layout.
        with tempfile.TemporaryDirectory(prefix='spectrum-example-') as directory:
            work = Path(directory)
            for name, data in (('bitmap.bin', bitmap), ('attributes.bin', attrs),
                               ('engine.bin', engine), ('viewer.bin', viewer),
                               ('initial_attributes.bin', initial_attributes(attrs))):
                (work/name).write_bytes(data)
            shutil.copyfile(base/'example.asm', work/'example.asm')
            example, _ = assemble(pasmo, 'example.asm', work, 'picture')
            if example != compose_ram(bitmap, attrs, engine, viewer):
                raise ValueError('Assembled example does not match the documented memory layout')
            (output/'picture.ram').write_bytes(example)
        snapshot = make_snapshot(bitmap, attrs, engine, viewer, target)
        (output/'picture.sna').write_bytes(snapshot)
        print(f'Built {target} picture.sna ({len(snapshot)} bytes); example RAM verified.')
    else:
        print('Viewer and engine rebuilt. No picture assets in this directory.')


if __name__ == '__main__':
    main()
