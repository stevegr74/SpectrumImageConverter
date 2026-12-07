"""Rebuild a Gigascreen player/SNA with Python stdlib and PASMO 0.5.3+."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

try:
    from .player import make_snapshot
except ImportError:
    from player import make_snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pasmo', default='pasmo')
    parser.add_argument('--output', type=Path, default=Path('build'))
    parser.add_argument('--update-assets', action='store_true', help='Maintainer: update bundled JSON')
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    source = base/'viewer/viewer.asm' if (base/'viewer').is_dir() else base/'viewer.asm'
    assembler = shutil.which(args.pasmo) or str(Path(args.pasmo).resolve())
    with tempfile.TemporaryDirectory(prefix='gigascreen-build-') as directory:
        work = Path(directory)
        shutil.copyfile(source,work/'viewer.asm')
        subprocess.run([assembler,'--bin','viewer.asm','viewer.bin','viewer.sym'],cwd=work,check=True)
        viewer = (work/'viewer.bin').read_bytes()
        symbols = {}
        for line in (work/'viewer.sym').read_text().splitlines():
            match = re.match(r'([A-Za-z_]\w*)\s+EQU\s+0([0-9A-F]+)H',line,re.I)
            if match:
                symbols[match[1]] = int(match[2],16)
    if symbols.get('entry') != 0x8000 or symbols.get('interrupt_handler') != 0x8100:
        raise ValueError('Unexpected player memory layout')
    output = args.output.resolve()
    output.mkdir(parents=True,exist_ok=True)
    (output/'viewer.bin').write_bytes(viewer)
    if args.update_assets:
        record = {'assembler':'PASMO 0.5.3','hex':viewer.hex(),
                  'sha256':hashlib.sha256(viewer).hexdigest(),'symbols':symbols,
                  'source_sha256':hashlib.sha256(source.read_text(encoding='utf-8').encode()).hexdigest()}
        (base/'assets.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    if (base/'frame_a.scr').exists():
        snapshot = make_snapshot((base/'frame_a.scr').read_bytes(),(base/'frame_b.scr').read_bytes(),viewer)
        (output/'picture.sna').write_bytes(snapshot)
        example = source.parent/'example.asm'
        if example.exists():
            with tempfile.TemporaryDirectory(prefix='gigascreen-example-') as directory:
                work = Path(directory)
                for name in ('frame_a.scr','frame_b.scr'):
                    shutil.copyfile(base/name,work/name)
                shutil.copyfile(example,work/'example.asm')
                (work/'viewer.bin').write_bytes(viewer)
                subprocess.run([assembler,'--bin','example.asm','example.bin'],cwd=work,check=True)
                image = (work/'example.bin').read_bytes()
            if (image[0x2000:0x3B00] != (base/'frame_a.scr').read_bytes()
                or image[0x6000:0x7B00] != (base/'frame_b.scr').read_bytes()):
                raise ValueError('Loader example data layout mismatch')
            (output/'loader_example.bin').write_bytes(image)
            sample = bytearray(snapshot)
            sample[27:49179] = image+bytes(49152-len(image))
            sample[49179:49181] = (0x9000).to_bytes(2,'little')
            sample[-16384:] = bytes(16384)  # Loader must populate bank 7 itself.
            (output/'loader_example.sna').write_bytes(sample)
        print('Built 128K PAL picture.sna:',len(snapshot),'bytes')
    else:
        print('Player rebuilt:',len(viewer),'bytes')


if __name__ == '__main__':
    main()
