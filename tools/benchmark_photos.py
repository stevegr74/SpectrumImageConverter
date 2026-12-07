"""Local-only photo comparisons and component ablations; no uploads or AI models."""
import argparse
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image, ImageOps, ImageFilter, ImageChops, ImageStat, ImageDraw
import spectrum_converter as converter
from processing.photo import PhotoOptions
from processing.perceptual import rgb_to_lab, delta_e_2000


def metrics(source, preview, top=0):
    # Compare at equal framing. Blur only the colour/tone assessment to integrate
    # the dither; measure local structural similarity and edges separately.
    box = (0, top, 256, 192)
    a = source.crop(box).filter(ImageFilter.GaussianBlur(1.1))
    b = preview.crop(box).filter(ImageFilter.GaussianBlur(1.1))
    small_a, small_b = a.resize((64,46)), b.resize((64,46))
    colour = sum(delta_e_2000(rgb_to_lab(x),rgb_to_lab(y)) for x,y in
                 zip(small_a.get_flattened_data(),small_b.get_flattened_data()))/(64*46)
    ga, gb = ImageOps.grayscale(a), ImageOps.grayscale(b)
    similarities = []
    for y in range(0,ga.height-7,8):
        for x in range(0,ga.width,8):
            aa = list(ga.crop((x,y,x+8,y+8)).get_flattened_data())
            bb = list(gb.crop((x,y,x+8,y+8)).get_flattened_data())
            ma, mb = sum(aa)/64, sum(bb)/64
            va, vb = sum((v-ma)**2 for v in aa)/64, sum((v-mb)**2 for v in bb)/64
            cov = sum((v-ma)*(w-mb) for v,w in zip(aa,bb))/64
            similarities.append(((2*ma*mb+6.5025)*(2*cov+58.5225))/
                                ((ma*ma+mb*mb+6.5025)*(va+vb+58.5225)))
    edge = ImageStat.Stat(ImageChops.difference(ga.filter(ImageFilter.FIND_EDGES),
                                                gb.filter(ImageFilter.FIND_EDGES))).mean[0]
    return {'delta_e_2000':colour, 'local_ssim':sum(similarities)/len(similarities),
            'edge_mae':edge, 'legacy_score':converter.portrait_accuracy_score(source,preview)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=ROOT/'Input')
    parser.add_argument('--output',type=Path,default=ROOT/'Output/photo_benchmark')
    parser.add_argument('--display',choices=('standard','multicolour','both'),default='both')
    parser.add_argument('--ablations',action='store_true')
    parser.add_argument('--focus-box',nargs=4,type=float)
    parser.add_argument('--synthetic',action='store_true',help='Use original generated fixtures instead of input photographs')
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    settings = PhotoOptions(focus_box=tuple(args.focus_box) if args.focus_box else None)
    variants = [('Established photo',None),('Combined experiment',settings)]
    if args.ablations:
        variants += [('RGB matching',replace(settings,metric='rgb')),
                     ('Without edge protection',replace(settings,edge_aware=False)),
                     ('Without preparation',replace(settings,denoise=False,detail=0)),
                     ('Without neighbours',replace(settings,neighbourhood=False)),
                     ('Without focus',replace(settings,focus_box=None)),
                     ('Linear light',replace(settings,linear_light=True))]
    if args.synthetic:
        from tests.synthetic import synthetic_image
        samples = [('generated subject',synthetic_image())]
        # Deterministic colour/texture and geometric detail fixtures complement
        # the illustrative subject; they do not substitute for diverse real photos.
        gradient = Image.new('RGB',(256,192))
        gradient.putdata([(x,round(y*255/191),(x+y)//2) for y in range(192) for x in range(256)])
        samples.append(('tone and colour ramps',gradient))
        edges = Image.new('RGB',(256,192),(215,215,215));draw = ImageDraw.Draw(edges)
        for x in range(5,250,9):draw.line((x,0,255-x,191),fill=(25,35,55),width=1)
        samples.append(('fine edges',edges))
    else:
        samples = []
        for path in sorted(args.input.iterdir()):
            if path.suffix.lower() in ('.jpg','.jpeg','.png','.bmp','.webp','.tif','.tiff'):
                with Image.open(path) as image:samples.append((path.name,ImageOps.exif_transpose(image).convert('RGB')))
    if not samples:
        parser.error('No supported input pictures')
    records=[]
    for index,(name,source) in enumerate(samples):
        for display in (('standard','multicolour') if args.display=='both' else (args.display,)):
            framed,_ = converter.frame_portrait(source,fit='crop',size=converter.display_size(display))
            target = Image.new('RGB',(256,192));target.paste(framed,(0,8 if display=='multicolour' else 0))
            row = Image.new('RGB',(256*(len(variants)+1),220),'white');draw=ImageDraw.Draw(row)
            row.paste(target,(0,27));draw.text((4,5),'Framed original',fill='black')
            for column,(label,options) in enumerate(variants,1):
                start=time.perf_counter()
                look='photo' if options is None else 'perceptual'
                prepared=converter.prepare_portrait(source,fit='crop',preset=look,display_mode=display,photo_options=options)
                screen,preview=converter.convert_portrait(prepared,look,display)
                values=metrics(target,preview,8 if display=='multicolour' else 0)
                record={'image':name,'display':display,'variant':label,'settings':asdict(options) if options else None,
                        'screen_sha256':hashlib.sha256(screen).hexdigest(),'seconds':time.perf_counter()-start,**values}
                records.append(record)
                row.paste(preview,(256*column,27));draw.text((256*column+4,5),label+' DE %.2f'%values['delta_e_2000'],fill='black')
                print(json.dumps(record),flush=True)
            row.save(args.output/f'{index:02d}_{display}_comparison.png')
    (args.output/'metrics.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    report=['# Local photographic benchmark','', 'Lower Delta E / edge error and higher SSIM are better. Numerical wins do not prove visual preference.',
            'These files may contain private images. Do not commit or upload them.','',
            '| Image | Mode | Variant | Delta E 2000 | Local SSIM | Edge error |',
            '| --- | --- | --- | ---: | ---: | ---: |']
    for r in records:report.append(f"| {r['image']} | {r['display']} | {r['variant']} | {r['delta_e_2000']:.3f} | {r['local_ssim']:.4f} | {r['edge_mae']:.3f} |")
    report += ['', '## Comparison pictures', '']
    for index,(name,_) in enumerate(samples):
        for display in (('standard','multicolour') if args.display=='both' else (args.display,)):
            report.append(f'- [{name} ({display})]({index:02d}_{display}_comparison.png)')
    (args.output/'REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf-8')


if __name__=='__main__':main()
