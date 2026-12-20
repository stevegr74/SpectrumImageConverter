"""Execute exported photo snapshots in Derby and compare completed ULA frames."""
import argparse
from html import escape
import json
from pathlib import Path
import re
import subprocess
import sys
from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gigascreen.conversion import blend_frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--harness', type=Path, required=True)
    parser.add_argument('--input', type=Path, default=ROOT/'Output')
    args = parser.parse_args()
    output = args.input/'derby_validation'
    output.mkdir(exist_ok=True)
    records = []
    for selected in json.loads((args.input/'settings.json').read_text()):
        source = args.input/next(p for p in selected['outputs'] if p.endswith('.sna'))
        stem = source.stem
        gigascreen = selected['display'] == 'gigascreen'
        expected = [Image.open(args.input/(stem+suffix)).convert('RGB').resize((256,192),Image.Resampling.NEAREST)
                    for suffix in (('_frame_a.png','_frame_b.png') if gigascreen else ('_preview.png',))]
        captures = []
        record = {'snapshot':source.name, 'display':selected['display'], 'frames':[]}
        for frames in (60,61):
            command = ['dotnet', str(args.harness.resolve()), str(source.resolve()),
                       'model=128k', f'frames={frames}', 'quiet=1']
            run = subprocess.run(command, capture_output=True, text=True, check=True)
            (output/f'{stem}_{frames}_harness.log').write_text(run.stdout,encoding='utf-8')
            match = re.search(r'^Harness frame image: (.+)$',run.stdout,re.M)
            if match is None:
                raise RuntimeError(run.stdout)
            capture_path = Path(match[1].strip())
            with Image.open(capture_path) as image:
                image.save(output/f'{stem}_{frames}_capture.png')
                raw = image.convert('RGB').crop((32,24,288,216))
            normalized = Image.new('RGB',raw.size)
            normalized.putdata([tuple(205 if v == 215 else v for v in rgb) for rgb in raw.get_flattened_data()])
            mismatches = [sum(a!=b for a,b in zip(normalized.get_flattened_data(),e.get_flattened_data())) for e in expected]
            phase = mismatches.index(min(mismatches))
            raw_mismatches = sum(a!=b for a,b in zip(raw.get_flattened_data(),expected[phase].get_flattened_data()))
            normalized.save(output/f'{stem}_{frames}_normalized.png')
            captures.append(normalized)
            state = capture_path.with_suffix('.txt').read_text()
            bank = int(re.search(r'ScreenBank=(\d)',state)[1])
            check = dict(frame=frames,phase=('A','B')[phase] if gigascreen else 'static',
                         screen_bank=bank,normalized_mismatches=min(mismatches),
                         raw_palette_mismatches=raw_mismatches,pixels_compared=49152)
            record['frames'].append(check)
            if min(mismatches):
                raise AssertionError(f'{source.name}: {check}')
        if gigascreen:
            if record['frames'][0]['screen_bank'] == record['frames'][1]['screen_bank']:
                raise AssertionError('Gigascreen did not alternate screen banks')
            if expected[0].tobytes()!=expected[1].tobytes() and captures[0].tobytes()==captures[1].tobytes():
                raise AssertionError('Gigascreen did not alternate pictures')
            actual = blend_frames(*captures)
            predicted = Image.open(args.input/(stem+'_blended_estimate.png')).convert('RGB').resize((256,192),Image.Resampling.NEAREST)
        else:
            actual,predicted = captures[0],expected[0]
        difference = ImageChops.difference(actual,predicted)
        record['prediction_mismatches'] = sum(a!=b for a,b in zip(actual.get_flattened_data(),predicted.get_flattened_data()))
        assert record['prediction_mismatches'] == 0
        actual.save(output/(stem+'_actual.png'))
        comparison = Image.new('RGB',(768,216),'white')
        draw = ImageDraw.Draw(comparison)
        for column,(label,image) in enumerate((('Converter prediction',predicted),('Derby (palette normalized)',actual),('Difference',difference))):
            draw.text((256*column+4,4),label,fill='black')
            comparison.paste(image,(256*column,24))
        comparison.save(output/(stem+'_comparison.png'))
        records.append(record)
        (output/'results.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(record),flush=True)
    write_report(output, records)
    print(f'PASS: {len(records)} snapshots; {sum(len(r["frames"]) for r in records)} executed ULA frames; every normalized pixel matches.')


def write_report(output, records):
    count=len(records)
    frames=sum(len(r['frames']) for r in records)
    pixels=sum(frame['pixels_compared'] for r in records for frame in r['frames'])
    report = ['# Derby verification', '',
        f'All {count} photo snapshots were executed using Derby.ManualHarness and its actual CPU/ULA emulation, built from the local Derby source.',
        f'Completed ULA frames 60 and 61 were captured for each snapshot: {frames} frames and {pixels:,} pixels.', '',
        'Every pixel matches after mapping Derby normal palette intensity 215 to the converter intensity 205. Raw RGB colours therefore differ slightly. Bright intensity remains 255.', '',
        'Both Gigascreen phases match their exported frames, screen banks alternate, and the normalized two-frame RGB average exactly matches the blended prediction.',
        'The static blended picture does not predict temporal flicker or how a monitor and viewer integrate alternating frames. Individual Gigascreen frames have much harsher colours. No claim of physical-hardware or perceptual equivalence is made.', '',
        '| Snapshot | Normalized mismatching pixels (60 / 61) | Prediction mismatch |',
        '| --- | ---: | ---: |']
    for record in records:
        counts = ' / '.join(str(frame['normalized_mismatches']) for frame in record['frames'])
        report.append(f'| {record["snapshot"]} | {counts} | {record["prediction_mismatches"]} |')
    (output/'REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    sections = []
    for record in records:
        stem = Path(record['snapshot']).stem
        sections.append(f'<h2>{escape(stem)}</h2><img src="{escape(stem)}_comparison.png">')
    reality=('<h2>Gigascreen: individual frames and their average</h2><img src="gigascreen_reality_check.png">'
             if (output/'gigascreen_reality_check.png').is_file() else '')
    html = ('<!doctype html><meta charset="utf-8"><title>Derby output verification</title>'
            '<style>body{font:16px system-ui;background:#202329;color:white;margin:24px}'
            'img{max-width:100%;image-rendering:pixelated}a{color:#9dd4ff}</style>'
            f'<h1>Derby output verification</h1><p>All {count} snapshots match: {frames} executed ULA frames, '
            f'{pixels:,} pixels, zero mismatches after normalizing palette intensity 215 to 205.</p>'
            '<p>Gigascreen predictions match the two-frame average. Individual frames look harsher; '
            'a static average does not predict flicker or monitor appearance.</p>'
            '<p><a href="REPORT.md">Report</a> · <a href="results.json">Measurements</a></p>'
            +reality+''.join(sections))
    (output/'index.html').write_text(html,encoding='utf-8')


if __name__ == '__main__':
    main()
