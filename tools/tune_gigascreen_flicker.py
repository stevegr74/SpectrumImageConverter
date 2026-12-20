"""Compare photo fidelity and temporal contrast using actual Derby ULA captures.

This is a reproducible finite search and a heuristic preference, not a model of
human flicker sensitivity. Original inputs and the previous exports are retained.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from html import escape
import json
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image, ImageChops, ImageDraw
from application import api
from gigascreen import png, viewer_assets
from gigascreen.player import make_snapshot
from gigascreen.conversion import blend_frames, decode_screen
from tools.tune_photos import prepare_subject
from tools.benchmark_photos import metrics

# Above .25, squared-error temporal mixing cannot beat static endpoints.
# Keep .3 as the existing GUI's less-flicker reference and spend the search
# on the transition rather than repeatedly rendering equivalent static cases.
PENALTIES = (.06, .12, .15, .18, .2, .22, .24, .3)
LOOKS = ('photo', 'studio', 'balanced')


def temporal_metrics(first, second, box):
    a = list(first.crop(box).get_flattened_data())
    b = list(second.crop(box).get_flattened_data())
    light = sorted(abs(.299*(x[0]-y[0])+.587*(x[1]-y[1])+.114*(x[2]-y[2])) for x,y in zip(a,b))
    count = len(light)
    return {'mean_luma_delta':sum(light)/count,
            'p95_luma_delta':light[min(count-1, int(.95*count))],
            'max_luma_delta':light[-1],
            'mean_rgb_delta':sum(sum(abs(u-v) for u,v in zip(x,y))/3 for x,y in zip(a,b))/count,
            'fraction_luma_over_40':sum(v>40 for v in light)/count,
            'fraction_changed':sum(x!=y for x,y in zip(a,b))/count}


def fidelity_score(values):
    return values['delta_e_2000']+12*(1-values['local_ssim'])+.12*values['edge_mae']


def temporal_cost(values):
    return (.12*values['mean_luma_delta']+.03*values['mean_rgb_delta']
            +.015*values['p95_luma_delta']+3*values['fraction_luma_over_40'])


def choose_balance(records):
    """Nearest ideal compromise, with each axis scaled per source photograph.

    Equal weight to relative fidelity loss and remaining temporal contrast.
    This avoids letting unrelated numeric units force every image to static.
    The .3 endpoint supplies the best static quality reference.
    """
    best_quality = min(r['fidelity_score'] for r in records)
    static_quality = min(r['fidelity_score'] for r in records if r['gigascreen_flicker']==.3)
    baseline = min((r for r in records if r['gigascreen_flicker']==.06),key=lambda r:r['fidelity_score'])
    span = max(static_quality-best_quality,1e-9)
    temporal_reference = max(baseline['temporal_cost'],1e-9)
    for r in records:
        r['fidelity_loss_relative_to_static'] = (r['fidelity_score']-best_quality)/span
        r['temporal_cost_relative_to_baseline'] = r['temporal_cost']/temporal_reference
        r['balance_score'] = (r['fidelity_loss_relative_to_static']**2
                              +r['temporal_cost_relative_to_baseline']**2)**.5
    best_score = min(r['balance_score'] for r in records)
    # Small metric differences do not establish a visual preference. Honour
    # the user's less-flicker preference among near-equal compromises.
    shortlist = [r for r in records if r['balance_score'] <= best_score*1.05+1e-12]
    return min(shortlist,key=lambda r:(r['temporal_cost'],r['fidelity_score'],r['preset']))


def capture(harness, snapshot, directory, frames, expected):
    run = subprocess.run(['dotnet', str(harness), str(snapshot), 'model=128k',
                          f'frames={frames}', 'quiet=1'],capture_output=True,text=True,check=True)
    (directory/f'frame_{frames}.log').write_text(run.stdout,encoding='utf-8')
    match = re.search(r'^Harness frame image: (.+)$',run.stdout,re.M)
    if not match:
        raise RuntimeError(run.stdout)
    path = Path(match[1].strip())
    with Image.open(path) as image:
        raw = image.convert('RGB').crop((32,24,288,216))
    raw.save(directory/f'derby_{frames}_raw.png')
    normalized = Image.new('RGB',raw.size)
    normalized.putdata([tuple(205 if c==215 else c for c in rgb) for rgb in raw.get_flattened_data()])
    errors = [sum(a!=b for a,b in zip(normalized.get_flattened_data(),frame.get_flattened_data())) for frame in expected]
    if min(errors):
        raise AssertionError(f'{snapshot}: Derby mismatches {errors}')
    state = path.with_suffix('.txt').read_text()
    bank = int(re.search(r'ScreenBank=(\d)',state)[1])
    normalized.save(directory/f'derby_{frames}.png')
    return normalized, {'frame':frames,'screen_bank':bank,'phase':errors.index(0),
                        'normalized_mismatches':0,'pixels_compared':49152}


def study_image(name, recipe, input_dir, study_dir, harness):
    start = time.perf_counter()
    folder = study_dir/Path(name).stem
    folder.mkdir(parents=True,exist_ok=True)
    with Image.open(input_dir/name) as image:
        subject = prepare_subject(image,recipe)
    target,mask = api.frame_portrait(subject,fit='contain')
    box = mask.getbbox() if mask is not None else (0,0,256,192)
    target.save(folder/'source.png')
    records = []
    for look in LOOKS:
        for penalty in PENALTIES:
            tag = f'{look}_p{penalty:g}'
            directory = folder/tag
            directory.mkdir(exist_ok=True)
            cached = directory/'metrics.json'
            if cached.is_file():
                records.append(json.loads(cached.read_text()))
                continue
            options = api.GigascreenOptions(penalty)
            prepared = api.prepare_source_image(subject,'portrait','contain',1,None,look,
                                                'gigascreen',gigascreen_options=options)
            screen,preview = api.render_prepared(prepared,'portrait','Floyd-Steinberg',1,look,'gigascreen')
            expected = [decode_screen(screen[:6912]),decode_screen(screen[6912:])]
            (directory/'frames.bin').write_bytes(screen)
            snapshot = directory/'picture.sna'
            snapshot.write_bytes(make_snapshot(screen[:6912],screen[6912:],viewer_assets()[0]))
            for label,frame in zip(('a','b'),expected):
                frame.save(directory/f'frame_{label}.png')
            preview.save(directory/'blend.png')
            captures,checks = [],[]
            for frames in (60,61):
                actual,check = capture(harness,snapshot,directory,frames,expected)
                captures.append(actual); checks.append(check)
            if checks[0]['screen_bank']==checks[1]['screen_bank']:
                raise AssertionError(f'{snapshot}: display banks did not alternate')
            if expected[0].tobytes()!=expected[1].tobytes() and checks[0]['phase']==checks[1]['phase']:
                raise AssertionError(f'{snapshot}: captured phases did not alternate')
            blended = blend_frames(*captures)
            if blended.tobytes()!=preview.tobytes():
                raise AssertionError(f'{snapshot}: incorrect blended prediction')
            fidelity = metrics(target,blended,region=box)
            temporal = temporal_metrics(*captures,box)
            quality = fidelity_score(fidelity)
            flicker = temporal_cost(temporal)
            record = dict(image=name,preset=look,gigascreen_flicker=penalty,
                          crop_box=recipe.get('crop_box'),content_box=box,fit='contain',exposure=1.,
                          display='gigascreen',photo_options=None,fidelity=fidelity,temporal=temporal,
                          fidelity_score=quality,temporal_cost=flicker,balance_score=quality+flicker,
                          derby_checks=checks,directory=str(directory.relative_to(study_dir)).replace('\\','/'))
            cached.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
            records.append(record)
    winner = choose_balance(records)
    result = {'image':name,'winner':winner,'candidates':records,'seconds':time.perf_counter()-start}
    (folder/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result


def write_report(study_dir, results):
    rows = []
    for result in results:
        name = result['image']
        winner = result['winner'] = choose_balance(result['candidates'])
        base = min((r for r in result['candidates'] if r['gigascreen_flicker']==.06),key=lambda r:r['fidelity_score'])
        result['baseline'] = base
        reduction = 100*(1-winner['temporal']['mean_luma_delta']/base['temporal']['mean_luma_delta']) if base['temporal']['mean_luma_delta'] else 0
        result['mean_luma_reduction_percent'] = reduction
        # Keep individual cached reports consistent with the final, normalized
        # selection score as well as the aggregate report.
        for candidate in result['candidates']:
            candidate['unscaled_score']=candidate['fidelity_score']+candidate['temporal_cost']
            (study_dir/candidate['directory']/'metrics.json').write_text(json.dumps(candidate,indent=2)+'\n',encoding='utf-8')
        (study_dir/Path(name).stem/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        cards = []
        # Show the strongest measured colour/detail candidate at each penalty,
        # and highlight the overall temporal/fidelity compromise.
        for penalty in PENALTIES:
            candidate = (winner if winner['gigascreen_flicker']==penalty else
                min((r for r in result['candidates'] if r['gigascreen_flicker']==penalty),key=lambda r:r['balance_score']))
            directory = candidate['directory']
            chosen = candidate==winner
            cards.append(f'<article class="{"selected" if chosen else ""}"><h3>Penalty {penalty:g} — {escape(candidate["preset"])}'
                         f'{" · SELECTED" if chosen else ""}</h3>'
                         f'<canvas width="256" height="192" data-a="{escape(directory)}/derby_60.png" '
                         f'data-b="{escape(directory)}/derby_61.png" data-blend="{escape(directory)}/blend.png"></canvas>'
                         f'<p>Colour error {candidate["fidelity"]["delta_e_2000"]:.2f}; SSIM {candidate["fidelity"]["local_ssim"]:.3f}<br>'
                         f'Brightness swing {candidate["temporal"]["mean_luma_delta"]:.1f}; p95 {candidate["temporal"]["p95_luma_delta"]:.1f}<br>'
                         f'Balance score {candidate["balance_score"]:.2f}</p><a href="{escape(directory)}/picture.sna">Run in Derby</a></article>')
        raster_note = ''
        if 'raster' in result:
            raster_note = (f'<p><strong>Overall recommendation: {"static raster multicolour" if result["recommended_display"]=="multicolour" else "Gigascreen"}.</strong> '
                f'Colour/detail error score: raster {result["raster"]["fidelity_score"]:.2f}, selected Gigascreen {winner["fidelity_score"]:.2f}; lower is better. '
                'Raster has no alternating-frame flicker. These scores compare each mode at its native image area.</p>')
        rows.append(f'<section><h2>{escape(name)}</h2>{raster_note}<p>Gigascreen compromise: {winner["preset"]}, penalty {winner["gigascreen_flicker"]:g}. '
                    f'Mean brightness swing reduced {reduction:.0f}% from the best-colour .06 baseline.</p>'
                    f'<div class="cards">'+''.join(cards)+'</div></section>')
    html = '''<!doctype html><meta charset="utf-8"><title>Derby Gigascreen flicker study</title>
<style>body{background:#181b21;color:#eee;font:16px system-ui;margin:24px}a{color:#9dd4ff}.cards{display:flex;flex-wrap:wrap;gap:16px}article{width:288px;padding:12px;background:#262c35}.selected{outline:3px solid #83dbb5}canvas{width:288px;height:216px;image-rendering:pixelated}h3{font-size:16px}button,select{padding:10px;font:inherit}.toolbar{position:sticky;top:0;padding:12px;background:#181b21;z-index:1}section{border-top:1px solid #555;margin-top:24px}</style>
<h1>Derby Gigascreen flicker study</h1><p>All candidates execute in Derby at frames 60/61. Palette normalized 215 → 205. Content-only measurements exclude letterboxing.</p>
<p>The selected compromise gives equal weight to relative colour/detail loss and remaining temporal contrast, each scaled for the individual image. Within 5% of the best compromise score, the calmer candidate is preferred. These are temporal-contrast proxies, not a validated human flicker model. The .06 baseline favors colour; .3 is the current GUI less-flicker reference, which becomes static for these pictures.</p>
<p><a href="results.json">All candidates and measurements</a> · <a href="REPORT.md">Summary table</a></p>
<p><a href="../index.html">Final exports and static raster alternatives</a> · <a href="review_all.jpg">All-picture overview</a> · <a href="before_flicker_tuning/index.html">Previous exports</a></p>
<div class="toolbar"><label>View <select id="mode"><option value="blend">Blended estimate</option><option value="a">Derby frame 60</option><option value="b">Derby frame 61</option><option value="alternate">Alternating Derby captures (browser timing)</option></select></label> <button id="pause">Pause</button><span> Alternation starts only when selected; browser timing differs from Derby.</span></div>
''' + ''.join(rows) + '''
<script>const panels=[...document.querySelectorAll('canvas')].map(c=>{const o={c,ctx:c.getContext('2d')};for(const k of ['a','b','blend']){o[k]=new Image();o[k].src=c.dataset[k]}return o});let running=true;document.querySelector('#pause').onclick=()=>{running=!running;document.querySelector('#pause').textContent=running?'Pause':'Resume'};function draw(t){if(running){const m=document.querySelector('#mode').value;const k=m==='alternate'?(Math.floor(t/20)%2?'a':'b'):m;for(const p of panels)if(p[k].complete)p.ctx.drawImage(p[k],0,0)}requestAnimationFrame(draw)}requestAnimationFrame(draw);</script>'''
    (study_dir/'index.html').write_text(html,encoding='utf-8')
    lines = ['# Gigascreen flicker balance in Derby','',
             f'{len(PENALTIES)} penalties × {len(LOOKS)} looks × {len(results)} images = {sum(len(r["candidates"]) for r in results)} candidates. Each candidate is executed in Derby at frames 60 and 61.','',
             'Colour/detail score = Delta E + 12 × (1 − local SSIM) + .12 × edge error.',
             'Temporal cost = .12 × mean luminance change + .03 × mean RGB change + .015 × 95th percentile luminance change + 3 × fraction with luminance change > 40.',
             'For each image, fidelity loss is scaled from the best colour/detail candidate (0) to the best .3 static candidate (1). Temporal cost is scaled to the best-colour .06 baseline (1). Select the closest point to the ideal (0, 0), giving both axes equal weight.',
             'Among candidates within 5% of the best compromise score, prefer lower temporal contrast. This treats tiny metric differences as inconclusive while honoring the less-flicker preference.',
             'Measurements cover only the image content, excluding black bars. Luminance uses encoded RGB weights .299/.587/.114; costs are a documented preference heuristic, not a perceptual flicker model.','',
             '| Image | Look | Penalty | Colour error | SSIM | Mean brightness swing | Reduction vs .06 |',
             '| --- | --- | ---: | ---: | ---: | ---: | ---: |']
    for result in results:
        r=result['winner']
        lines.append(f'| {result["image"]} | {r["preset"]} | {r["gigascreen_flicker"]:g} | {r["fidelity"]["delta_e_2000"]:.2f} | {r["fidelity"]["local_ssim"]:.3f} | {r["temporal"]["mean_luma_delta"]:.1f} | {result["mean_luma_reduction_percent"]:.0f}% |')
    if any('raster' in r for r in results):
        lines += ['', '## Static raster comparison', '',
            'Static raster has no alternating-frame flicker. The recommendation below compares its colour/detail error against the reduced-flicker Gigascreen compromise for each picture. Gigascreen at .06 can retain more blended colour/detail but has higher temporal contrast.', '',
            '| Image | Raster colour/detail error | Gigascreen compromise error | Recommended view |',
            '| --- | ---: | ---: | --- |']
        for result in results:
            if 'raster' in result:
                lines.append(f'| {result["image"]} | {result["raster"]["fidelity_score"]:.2f} | {result["winner"]["fidelity_score"]:.2f} | {result["recommended_display"]} |')
    (study_dir/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (study_dir/'results.json').write_text(json.dumps(results,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--harness',type=Path,required=True)
    parser.add_argument('--input',type=Path,default=ROOT/'Input')
    parser.add_argument('--output',type=Path,default=ROOT/'Output')
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    study=args.output.resolve()/'flicker_study'
    study.mkdir(exist_ok=True,parents=True)
    recipes=json.loads((args.output/'recipes.json').read_text(encoding='utf-8-sig'))
    results=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures={pool.submit(study_image,name,recipe,args.input.resolve(),study,args.harness.resolve()):name for name,recipe in recipes.items()}
        for future in as_completed(futures):
            result=future.result();results.append(result)
            results.sort(key=lambda r:list(recipes).index(r['image']))
            write_report(study,results)
            print(json.dumps({'image':result['image'],'winner':result['winner'],'completed':len(results)}),flush=True)


if __name__=='__main__':
    main()
