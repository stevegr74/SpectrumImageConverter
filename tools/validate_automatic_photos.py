"""Profile-free end-to-end photo audit: exports, crop sheets and Derby frames.

No recipe/profile is read. Each export explicitly disables profile lookup and
must report a real rendering comparison. Reports and private photos stay local.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from html import escape
import json
from pathlib import Path
import subprocess
import sys
import zipfile
from PIL import Image,ImageOps,ImageDraw

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from application.api import convert


def export_one(source,output):
    files=convert(source,output,automatic=True,use_profiles=False)
    metadata=json.loads(next(p for p in files if p.name.endswith('_settings.json')).read_text())
    selection=metadata['automatic']
    if metadata['automatic_profiles_enabled'] or selection['settings_origin']!='render comparison' or len(selection['candidates'])!=6:
        raise AssertionError(f'{source.name}: profile-free analysis was bypassed')
    if next(p for p in files if p.suffix=='.sna').stat().st_size!=131103:
        raise AssertionError('Expected a runnable 128K raster snapshot')
    with zipfile.ZipFile(next(p for p in files if p.suffix=='.zip')) as pack:
        if pack.testzip() is not None:
            raise AssertionError('Invalid developer pack')
    with Image.open(source) as raw:
        original=ImageOps.exif_transpose(raw).convert('RGB')
    thumb=ImageOps.pad(original,(384,288),color='#101216')
    scale=min(384/original.width,288/original.height)
    ox,oy=(384-original.width*scale)/2,(288-original.height*scale)/2
    l,t,r,b=selection['crop_box']
    ImageDraw.Draw(thumb).rectangle((ox+l*scale,oy+t*scale,ox+r*scale,oy+b*scale),outline='#30bfff',width=2)
    thumb.save(output/(source.stem+'_source_crop.png'))
    return dict(image=source.name,display='multicolour',outputs=[p.name for p in files],
                selection=selection,profiles_enabled=False)


def write_report(output,records):
    frames=json.loads((output/'derby_validation/results.json').read_text())
    evidence={r['snapshot']:r for r in frames}
    sheet=Image.new('RGB',(1024,len(records)*220),'#24262c')
    draw=ImageDraw.Draw(sheet);sections=[]
    for row,record in enumerate(records):
        stem=Path(record['image']).stem
        snapshot=next(p for p in record['outputs'] if p.endswith('.sna'))
        preview=next(p for p in record['outputs'] if p.endswith('_preview.png') and 'fallback' not in p)
        actual='derby_validation/'+Path(snapshot).stem+'_actual.png'
        source=stem+'_source_crop.png'
        selection=record['selection'];record['derby']=evidence[snapshot]
        for column,(label,path) in enumerate((('Source / automatic crop',source),('Converter preview',preview),('Derby frame 60',actual))):
            with Image.open(output/path) as image:
                tile=ImageOps.pad(image.convert('RGB'),(256,192),color='black')
                sheet.paste(tile,(column*256,row*220+25))
            draw.text((column*256+3,row*220+4),record['image'][:33] if column==0 else label,fill='white')
        draw.text((775,row*220+40),selection['preset'],fill='white')
        draw.text((775,row*220+64),str(tuple(selection['crop_box'])),fill='white')
        draw.text((775,row*220+88),'6 settings; profiles disabled',fill='white')
        sections.append(f'<section><h2>{escape(record["image"])}</h2><div><img src="{escape(source)}"><img src="{escape(preview)}"><img src="{escape(actual)}"></div>'
            f'<p>{escape(selection["preset"])}; {escape(selection["framing"])}; crop {selection["crop_box"]}. '
            f'All {sum(f["pixels_compared"] for f in evidence[snapshot]["frames"]):,} Derby pixels match after palette normalization.</p>'
            f'<a href="{escape(snapshot)}">128K snapshot</a></section>')
    sheet.save(output/'overview.jpg',quality=95)
    html=('<!doctype html><meta charset="utf-8"><title>Profile-free automatic conversion</title>'
          '<style>body{background:#202329;color:#eee;font:16px system-ui;margin:24px}a{color:#9dd4ff}'
          'section{border-top:1px solid #555;padding-top:12px}img{width:320px;height:240px;object-fit:contain;image-rendering:pixelated}</style>'
          '<h1>Profile-free automatic conversion in Derby</h1>'
          f'<p>All {len(records)} inputs, saved profiles disabled, six settings compared per image. Left: original and detected crop. Centre: converter preview. Right: actual Derby capture.</p>'
          '<p>Close portraits use local face detection with hair/shoulder context; ambiguous scenes keep the whole image. Full-length subjects and paws/feet are preserved rather than aggressively cropped.</p>'
          '<p><a href="overview.jpg">All-image overview</a> · <a href="results.json">Settings and evidence</a> · <a href="derby_validation/index.html">Derby comparisons</a></p>'+''.join(sections))
    (output/'index.html').write_text(html,encoding='utf-8')
    (output/'results.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=ROOT/'Input')
    parser.add_argument('--output',type=Path,default=ROOT/'Output/profile_free')
    parser.add_argument('--harness',type=Path,required=True)
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    sources=sorted(p for p in args.input.iterdir() if p.suffix.lower() in ('.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff'))
    if not sources:
        parser.error('No supported input images')
    output=args.output.resolve();output.mkdir(parents=True,exist_ok=True)
    records=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures=[pool.submit(export_one,p.resolve(),output) for p in sources]
        for future in as_completed(futures):
            record=future.result();records.append(record)
            records.sort(key=lambda r:r['image'])
            (output/'settings.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
            print(json.dumps({'image':record['image'],'crop_box':record['selection']['crop_box'],
                              'preset':record['selection']['preset'],'completed':len(records)}),flush=True)
    subprocess.run([sys.executable,str(ROOT/'tools/validate_photo_outputs.py'),
                    '--input',str(output),'--harness',str(args.harness.resolve())],check=True)
    write_report(output,records)
    print(f'PASS: {len(records)} profile-free automatic exports and Derby comparisons.')


if __name__=='__main__':
    main()
