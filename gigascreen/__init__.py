"""ROM-free 128K PAL Gigascreen snapshot and deterministic developer exports."""
from functools import lru_cache
import hashlib
from io import BytesIO
import json
from pathlib import Path
import zipfile
from PIL import Image, ImageChops
from .player import make_snapshot, validate_screen
from .conversion import decode_screen, blend_frames
from .options import GigascreenOptions

BASE = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def viewer_assets():
    record = json.loads((BASE/'assets.json').read_text(encoding='utf-8'))
    data = bytes.fromhex(record['hex'])
    if hashlib.sha256(data).hexdigest() != record['sha256']:
        raise ValueError('Gigascreen player checksum mismatch')
    return data,record['symbols']


def png(image):
    stream = BytesIO()
    image.save(stream,format='PNG')
    return stream.getvalue()


def animated_gif(frames):
    stream = BytesIO()
    frames[0].save(stream,format='GIF',save_all=True,append_images=[frames[1]],
                   duration=[20,20],loop=0,disposal=2,optimize=False)
    return stream.getvalue()


def export_files(screen, preview, machine, context, fallback=None):
    if machine != '128k' or len(screen) != 13824 or fallback is None:
        raise ValueError('Gigascreen needs 128k, two SCR frames and a standard fallback')
    validate_screen(fallback[0])
    if fallback[1].size != (256,192):
        raise ValueError('Gigascreen fallback preview must be 256x192')
    first,second = screen[:6912],screen[6912:]
    frames = decode_screen(first),decode_screen(second)
    blended = blend_frames(*frames)
    if preview.size != (256,192) or preview.tobytes() != blended.tobytes():
        raise ValueError('Gigascreen preview does not match its two exported frames')
    viewer,symbols = viewer_assets()
    snapshot = make_snapshot(first,second,viewer)
    native_files = {'frame_a.scr':first,'frame_b.scr':second,'frames.bin':screen,
        'frame_a.png':png(frames[0]),'frame_b.png':png(frames[1]),
        'blended_estimate.png':png(blended),'alternating.gif':animated_gif(frames),
        'difference.png':png(ImageChops.difference(*frames)),
        'fallback.scr':fallback[0],'fallback.png':png(fallback[1]),
        'picture.sna':snapshot,'viewer.bin':viewer}
    for name in ('build.py','player.py','DEVELOPER.md','LICENSE.md'):
        native_files[name] = (BASE/name).read_text(encoding='utf-8').encode()
    for name in ('viewer.asm','example.asm'):
        native_files[name] = (BASE/'viewer'/name).read_text(encoding='utf-8').encode()
    manifest = {'format':'spectrum-image-converter/gigascreen','version':1,
        'target':'128k','timing':'PAL','canvas':[256,192],'frame_rate':'one switch per PAL frame (~50 Hz)',
        'blend_estimate':'50/50 encoded-RGB average, rounded half-up; not a hardware/flicker simulation',
        'frames':{'bank5':'frame_a.scr','bank7':'frame_b.scr'},
        'memory':{'viewer':32768,'viewer_size':len(viewer),'im2_table':[48640,48896],
                  'standalone_stack':48624,'paged_bank':0,'initial_7ffd':16},
        'api':symbols,'conversion':context,'diagnostics':preview.info.get('gigascreen_stats',{}),
        'sha256':{name:hashlib.sha256(data).hexdigest() for name,data in native_files.items()}}
    native_files['manifest.json'] = (json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
    archive = BytesIO()
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as pack:
        for name,data in sorted(native_files.items()):
            record = zipfile.ZipInfo(name,(1980,1,1,0,0,0))
            record.create_system = 3
            record.external_attr = 0o100644 << 16
            record.compress_type = zipfile.ZIP_DEFLATED
            pack.writestr(record,data)
    enlarge = lambda image:image.resize((768,576),Image.Resampling.NEAREST)
    return {'.sna':snapshot,'_frame_a.scr':first,'_frame_b.scr':second,'_frames.bin':screen,
            '_frame_a.png':png(enlarge(frames[0])),'_frame_b.png':png(enlarge(frames[1])),
            '_blended_estimate.png':png(enlarge(blended)),
            '_alternating.gif':animated_gif(tuple(enlarge(frame) for frame in frames)),
            '_difference.png':png(enlarge(ImageChops.difference(*frames))),
            '_fallback.scr':fallback[0],'_fallback_preview.png':png(enlarge(fallback[1])),
            '_developer.zip':archive.getvalue()}
