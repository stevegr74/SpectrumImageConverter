"""Execute the sample SNA files in a Derby manual harness and check every pixel.

Example: python tools/validate_multicolour.py --harness /path/to/harness.exe
The external emulator and its legally obtained ROMs are not distributed here.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import struct
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--harness', type=Path, required=True, help='Derby ManualHarness executable or DLL')
    parser.add_argument('--output', type=Path, help='Optional JSON validation report')
    args = parser.parse_args()
    harness = args.harness.resolve()
    prefix = ['dotnet', str(harness)] if harness.suffix.lower() == '.dll' else [str(harness)]
    results = []
    for target in ('48k', '128k'):
        stem = f'colour_test_color_multicolour_{target}'
        source = ROOT/'samples'/'multicolour'/(stem+'.sna')
        expected = Image.open(source.with_name(stem+'_preview.png')).convert('RGB')
        expected = expected.resize((256, 192), Image.Resampling.NEAREST)
        for frames, delay in ((6, 0), (8, 477), (60, 2700)):
            with tempfile.TemporaryDirectory(prefix='multicolour-startup-') as directory:
                path = source
                if delay:
                    # Execute an actual delay with interrupts disabled before entry.
                    # Advancing the CPU debug clock alone would desynchronise it
                    # from the harness's IRQ scheduler, which is not a real startup.
                    data = bytearray(source.read_bytes())
                    stub = b'\xf3\x01'+struct.pack('<H', delay)+b'\x0b\x78\xb1\x20\xfb\xc3\x00\x80'
                    data[27+0x5000:27+0x5000+len(stub)] = stub
                    pc_offset = 27+0x7FFE if target == '48k' else 49179
                    data[pc_offset:pc_offset+2] = struct.pack('<H', 0x9000)
                    path = Path(directory)/'delayed.sna'
                    path.write_bytes(data)
                command = prefix+[str(path), f'frames={frames}', f'model={target}', 'quiet=1']
                process = subprocess.run(command, capture_output=True, text=True, check=True)
            match = re.search(r'^Harness frame image: (.+)$', process.stdout, re.M)
            if match is None:
                raise RuntimeError('Harness did not report a captured ULA frame:\n'+process.stdout)
            capture = Path(match[1].strip())
            actual = Image.open(capture).convert('RGB').crop((32, 24, 288, 216))
            # Compare palette index + BRIGHT. Derby uses 215 for normal intensity;
            # this converter uses 205. That analogue-palette choice is not a timing error.
            normalized = [tuple(205 if channel == 215 else channel for channel in rgb)
                          for rgb in actual.get_flattened_data()]
            mismatches = sum(a != b for a, b in zip(normalized, expected.get_flattened_data()))
            record = {'target': target, 'frames': frames, 'startup_delay_iterations': delay,
                      'pixels_compared': 49152, 'mismatches': mismatches,
                      'snapshot_sha256': hashlib.sha256(source.read_bytes()).hexdigest()}
            results.append(record)
            print(json.dumps(record), flush=True)
            if mismatches:
                raise AssertionError('Executed raster does not match expected 8x2 colour/BRIGHT values')
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(results, indent=2)+'\n')
    print('All executed multicolour raster comparisons passed.')


if __name__ == '__main__':
    main()
