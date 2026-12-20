"""Export reviewed flicker-study selections, preserving the previous batch."""
import argparse
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from PIL import Image,ImageDraw
from application import api
from gigascreen.conversion import blend_frames,decode_screen
from exporters.providers import EXPORTERS
from tools.tune_photos import prepare_subject,write_report
from tools.tune_gigascreen_flicker import choose_balance,write_report as study_report,temporal_metrics,fidelity_score,PENALTIES,LOOKS
from tools.benchmark_photos import metrics


def assess_raster(subject,output,image_name):
    framed,mask=api.frame_portrait(subject,fit='contain',size=(256,184))
    target=Image.new('RGB',(256,192)); target.paste(framed,(0,8))
    canvas_mask=Image.new('L',(256,192)); canvas_mask.paste(mask,(0,8))
    box=canvas_mask.getbbox()
    capture=output/'derby_validation'/(Path(image_name).stem+'_tuned_multicolour_128k_actual.png')
    with Image.open(capture) as image:
        values=metrics(target,image.convert('RGB'),region=box)
    return dict(fidelity=values,fidelity_score=fidelity_score(values),temporal_cost=0,
                content_box=box,capture=str(capture.relative_to(output)).replace('\\','/'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'Output')
    parser.add_argument('--input',type=Path,default=ROOT/'Input')
    args=parser.parse_args()
    output=args.output.resolve()
    study=output/'flicker_study'
    recipes=json.loads((output/'recipes.json').read_text())
    results=[json.loads((study/Path(name).stem/'result.json').read_text()) for name in recipes]
    assert len(results)==len(recipes) and all(len(r['candidates'])==len(PENALTIES)*len(LOOKS) for r in results)
    study_report(study,results)
    previous=json.loads((output/'settings.json').read_text())
    archive=study/'before_flicker_tuning'
    archive.mkdir(exist_ok=True)
    names=[p for r in previous for p in r['outputs']]
    names+=['settings.json','index.html','overview.jpg','candidates.json','recipes.json']
    names+=[Path(n).stem+s for n in recipes for s in ('_crop.png','_comparison.png')]
    for name in names:
        if (output/name).is_file() and not (archive/name).exists():
            shutil.copy2(output/name,archive/name)
    if (output/'derby_validation').is_dir() and not (archive/'derby_validation').exists():
        shutil.copytree(output/'derby_validation',archive/'derby_validation')
    chosen={}
    for result in results:
        winner=choose_balance(result['candidates'])
        source=args.input/result['image']
        with Image.open(source) as image:
            subject=prepare_subject(image,recipes[result['image']])
        result['raster']=assess_raster(subject,output,result['image'])
        result['recommended_display']=('multicolour' if
            result['raster']['fidelity_score'] <= winner['fidelity_score']*1.05 else 'gigascreen')
        options=api.GigascreenOptions(winner['gigascreen_flicker'])
        prepared=api.prepare_source_image(subject,'portrait','contain',1,None,winner['preset'],
                                         'gigascreen',gigascreen_options=options)
        directory=study/winner['directory']
        screen=(directory/'frames.bin').read_bytes()
        a,b=decode_screen(screen[:6912]),decode_screen(screen[6912:])
        preview=blend_frames(a,b)
        preview.info['_gigascreen_frames']=(a,b)
        preview.info['gigascreen_stats']=dict(temporal_metrics(a,b,(0,0,256,192)),flicker_penalty=winner['gigascreen_flicker'])
        preview.info['gigascreen_dither']='Floyd-Steinberg'
        fallback=api.render_prepared(prepared,'portrait','Floyd-Steinberg',1,winner['preset'],'standard')
        context=dict(winner,mode='portrait',portrait_preset=winner['preset'],machine='128k',
                     gigascreen_options={'flicker_penalty':options.flicker_penalty},
                     note='Selected using content-only fidelity and measured Derby temporal contrast; see flicker_study.')
        stem=Path(result['image']).stem+'_tuned_gigascreen_128k'
        paths=[]
        for suffix,data in EXPORTERS['gigascreen'].files(screen,preview,'128k',context,fallback).items():
            if suffix=='.sna' and data!=(directory/'picture.sna').read_bytes():
                raise AssertionError('Final snapshot differs from the Derby-tested candidate')
            name=stem+suffix
            (output/name).write_bytes(data)
            paths.append(name)
        chosen[result['image']]=dict(winner,outputs=paths,recommended_display=result['recommended_display'],**winner['fidelity'])
    study_report(study,results)
    recommended={r['image']:r['recommended_display'] for r in results}
    selected=[chosen[r['image']] if r['display']=='gigascreen' else
              dict(r,recommended_display=recommended[r['image']]) for r in previous]
    (output/'settings.json').write_text(json.dumps(selected,indent=2)+'\n',encoding='utf-8')
    write_report(output,selected)
    # Show all pictures using actual normalized Derby captures, including raster.
    overview=Image.new('RGB',(1280,220*len(results)),'#202329')
    draw=ImageDraw.Draw(overview)
    for row,result in enumerate(results):
        name=result['image']; stem=Path(name).stem; winner=result['winner']; base=result['baseline']
        pictures=[('Source',study/stem/'source.png'),
                  ('Previous .06 blend',study/base['directory']/'blend.png'),
                  (f'Selected {winner["gigascreen_flicker"]:g} blend',study/winner['directory']/'blend.png'),
                  ('Selected Derby frame 60',study/winner['directory']/'derby_60.png'),
                  ('Static raster in Derby',output/'derby_validation'/(stem+'_tuned_multicolour_128k_actual.png'))]
        for column,(label,path) in enumerate(pictures):
            with Image.open(path) as image:
                overview.paste(image.convert('RGB').resize((256,192),Image.Resampling.NEAREST),(column*256,row*220+25))
            draw.text((column*256+3,row*220+4),name[:30] if column==0 else label,fill='white')
    overview.save(study/'review_all.jpg',quality=95)
    api.save_folder_locations(args.input,output)
    print(f'Exported {len(results)} reviewed Gigascreen selections. Previous exports preserved in '+str(archive))


if __name__=='__main__':
    main()
