"""Repeatable local photo tuning from a JSON recipe; sources are never modified.

Crop boxes use EXIF-oriented source pixels. Unlike the legacy manual crop,
the cropped subject is contained without distortion in each display area.
All selected exports and their settings stay under the output directory.
"""
import argparse
from dataclasses import asdict
from html import escape
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image, ImageOps, ImageEnhance, ImageDraw
from application import api
from exporters.providers import EXPORTERS
from tools.benchmark_photos import metrics


def prepare_subject(source, recipe):
    image = ImageOps.exif_transpose(source).convert('RGB')
    box = recipe.get('crop_box', [0, 0, image.width, image.height])
    if (len(box) != 4 or not all(isinstance(v, int) for v in box)
            or not 0 <= box[0] < box[2] <= image.width
            or not 0 <= box[1] < box[3] <= image.height):
        raise ValueError('Crop box must lie inside the EXIF-oriented source')
    return image.crop(box)


def write_report(output_dir, selected):
    rows = []
    for record in selected:
        name = record['image']
        stem = Path(name).stem + '_tuned_' + record['display'] + '_128k'
        preview = stem + ('_blended_estimate.png' if record['display'] == 'gigascreen' else '_preview.png')
        links = ' '.join(f'<a href="{escape(p, quote=True)}">{escape(Path(p).suffix)}</a>'
                         for p in record['outputs'] if p.endswith(('.sna', '.scr', '.zip', '.gif')))
        flicker = (f'; flicker penalty {record.get("gigascreen_flicker", .06):g}'
                   if record['display'] == 'gigascreen' else '')
        recommendation = ('<p><strong>'+('Recommended stable version' if record['display']=='multicolour' else 'Recommended compromise')+'</strong></p>'
                          if record.get('recommended_display')==record['display'] else '')
        rows.append(f'<article><h2>{escape(name)} — {record["display"]}</h2>'
                    f'{recommendation}'
                    f'<img src="{escape(preview, quote=True)}" width="512" height="384">'
                    f'<p>{escape(record["preset"])}; exposure ×{record["exposure"]}; '
                    f'crop {record["crop_box"]}; fit: contain{flicker}.</p><p>{links}</p>'
                    f'<a href="{escape(Path(name).stem, quote=True)}_comparison.png">Initial look comparison</a></article>')
    study_link = ('<p><a href="flicker_study/index.html">Derby colour/detail/flicker study and actual frame captures</a></p>'
                  if (output_dir/'flicker_study/results.json').is_file() else '')
    html = ('<!doctype html><meta charset="utf-8"><title>Tuned Spectrum photographs</title>'
            '<style>body{background:#17191e;color:#eee;font:16px system-ui;margin:32px}'
            'main{display:flex;flex-wrap:wrap;gap:24px}article{max-width:512px}'
            'img{image-rendering:pixelated;max-width:100%;height:auto}a{color:#9dd4ff;margin-right:12px}</style>'
            '<h1>Tuned Spectrum photographs</h1><p>128K PAL. Gigascreen previews are blended '
            'estimates; the actual alternating display can flicker. Raster is the static alternative.</p>'
            + study_link + '<p>Initial look comparisons use colour error + 12 × (1 − local SSIM) '
            '+ 0.12 × edge error. Subsequent Gigascreen flicker selections are documented in the study above. '
            'A finite local comparison, not a guarantee of a universal optimum. '
            'The input images are unchanged. Full-length crops are contained to preserve proportions.</p>'
            '<p><a href="settings.json">Selected settings</a><a href="candidates.json">All measurements</a>'
            '<a href="recipes.json">Crop recipes</a></p><main>' + ''.join(rows) + '</main>')
    (output_dir/'index.html').write_text(html, encoding='utf-8')
    names = list(dict.fromkeys(record['image'] for record in selected))
    overview = Image.new('RGB', (768, 220*len(names)), '#202329')
    draw = ImageDraw.Draw(overview)
    for row, name in enumerate(names):
        stem = Path(name).stem
        for column, display in enumerate(('source', 'multicolour', 'gigascreen')):
            path = output_dir/(stem+'_crop.png' if display == 'source' else
                stem+'_tuned_'+display+'_128k'+('_preview.png' if display == 'multicolour' else '_blended_estimate.png'))
            if path.is_file():
                with Image.open(path) as image:
                    thumbnail = ImageOps.pad(image.convert('RGB'), (256,192), color='black')
                    overview.paste(thumbnail, (256*column,220*row+25))
            draw.text((256*column+3,220*row+4), (name[:30] if column == 0 else display), fill='white')
    overview.save(output_dir/'overview.jpg', quality=95)


def tune(input_dir, output_dir, recipes):
    output_dir.mkdir(parents=True, exist_ok=True)
    records = []
    selected = []
    for name, recipe in recipes.items():
        with Image.open(input_dir / name) as source:
            subject = prepare_subject(source, recipe)
        comparisons = []
        winners = {}
        # Exposure changes are deliberately restrained and compared against the
        # unmodified source, so a pleasing grade cannot game its own reference.
        candidates = [('photo', 1.0, None), ('studio', 1.0, None),
                      ('balanced', 1.0, None),
                      ('perceptual', 1.0, api.PhotoOptions(detail=.6)),
                      ('perceptual', 1.12, api.PhotoOptions(detail=.9))]
        for display in ('multicolour', 'gigascreen'):
            framed, _ = api.frame_portrait(subject, fit='contain', size=api.display_size(display))
            target = Image.new('RGB', (256, 192))
            target.paste(framed, (0, 8 if display == 'multicolour' else 0))
            for look, exposure, options in candidates:
                if display == 'gigascreen' and look == 'perceptual':
                    continue
                start = time.perf_counter()
                adjusted = ImageEnhance.Brightness(subject).enhance(exposure)
                prepared = api.prepare_source_image(adjusted, 'portrait', 'contain', 1,
                    None, look, display, options)
                screen, preview = api.render_prepared(prepared, 'portrait',
                    'Floyd-Steinberg', 1, look, display)
                values = metrics(target, preview, 8 if display == 'multicolour' else 0)
                # Balanced colour/structure ranking, separately per display mode.
                score = values['delta_e_2000'] + 12 * (1-values['local_ssim']) + .12 * values['edge_mae']
                record = dict(image=name, display=display, preset=look,
                    exposure=exposure, photo_options=asdict(options) if options else None,
                    crop_box=recipe.get('crop_box'), fit='contain',
                    effective_dither=preview.info.get('gigascreen_dither' if display == 'gigascreen' else 'multicolour_dither'),
                    gigascreen_flicker=.06 if display == 'gigascreen' else None,
                    score=score, seconds=round(time.perf_counter()-start, 2), **values)
                records.append(record)
                comparisons.append((f'{display} {look} x{exposure:g}  {score:.2f}', preview.copy()))
                if display not in winners or score < winners[display][0]['score']:
                    winners[display] = (record, screen, preview, prepared)
                print(json.dumps(record), flush=True)
            record, screen, preview, prepared = winners[display]
            exporter = EXPORTERS[display]
            fallback = api.render_prepared(prepared, 'portrait', 'Floyd-Steinberg', 1, record['preset'], 'standard')
            context = dict(record, machine='128k', note=recipe.get('note', ''),
                gigascreen_options=asdict(api.GigascreenOptions()) if display == 'gigascreen' else None)
            stem = Path(name).stem + '_tuned' + exporter.suffix('128k')
            paths = []
            for suffix, data in exporter.files(screen, preview, '128k', context, fallback).items():
                path = output_dir / (stem + suffix)
                path.write_bytes(data)
                paths.append(path.name)
            record['outputs'] = paths
            selected.append(record)
        subject.thumbnail((512, 512), Image.Resampling.LANCZOS)
        subject.save(output_dir / (Path(name).stem + '_crop.png'))
        sheet = Image.new('RGB', (4*256, 3*220), 'white')
        draw = ImageDraw.Draw(sheet)
        for i, (label, preview) in enumerate([('Source crop', ImageOps.pad(subject, (256,192)))]+comparisons):
            x, y = i%4*256, i//4*220
            draw.text((x+3,y+4), label, fill='black')
            sheet.paste(preview, (x,y+25))
        sheet.save(output_dir / (Path(name).stem + '_comparison.png'))
        # Write progress after every completed image for recoverability.
        (output_dir/'settings.json').write_text(json.dumps(selected,indent=2)+'\n',encoding='utf-8')
        (output_dir/'candidates.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
        write_report(output_dir, selected)
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT/'Input')
    parser.add_argument('--output', type=Path, default=ROOT/'Output')
    parser.add_argument('--recipes', type=Path, required=True)
    args = parser.parse_args()
    recipes = json.loads(args.recipes.read_text(encoding='utf-8'))
    tune(args.input, args.output, recipes)
    api.save_folder_locations(args.input, args.output)


if __name__ == '__main__':
    main()
