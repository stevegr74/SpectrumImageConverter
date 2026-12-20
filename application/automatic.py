"""Shared, deterministic automatic conversion for desktop, CLI and exports."""
from collections import OrderedDict
from copy import deepcopy
from dataclasses import asdict, dataclass, replace
import hashlib
import json
from pathlib import Path
from threading import RLock
from PIL import Image, ImageOps
from processing.subject import subject_crop, validate_crop
from processing.framing import frame_portrait
from processing.photo import PhotoOptions
from processing.assessment import metrics
from spectrum.encoding import display_size
from gigascreen.options import GigascreenOptions
from .conversion import prepare_source_image, render_prepared

PROFILE_PATH=Path(__file__).resolve().parents[1]/'image_profiles.json'
_cache=OrderedDict()
_cache_lock=RLock()


def image_fingerprint(image):
    image=ImageOps.exif_transpose(image).convert('RGB')
    digest=hashlib.sha256(f'{image.width}x{image.height}:'.encode())
    digest.update(image.tobytes())
    return digest.hexdigest()


def load_profiles():
    try:
        data=json.loads(PROFILE_PATH.read_text(encoding='utf-8'))
        return data['images'] if data.get('version')==1 and isinstance(data.get('images'),dict) else {}
    except (OSError,ValueError,TypeError,AttributeError):
        return {}


@dataclass(frozen=True)
class AutomaticResult:
    prepared: Image.Image
    screen: bytes
    preview: Image.Image
    selection: dict


def _copy_result(result):
    preview=result.preview.copy()
    preview.info['_automatic_selection']=deepcopy(result.selection)
    return replace(result,prepared=result.prepared.copy(),preview=preview,
                   selection=deepcopy(result.selection))


def _quality(values):
    return values['delta_e_2000']+12*(1-values['local_ssim'])+.12*values['edge_mae']


def _temporal(frames,region):
    differences=[abs(.299*(a[0]-b[0])+.587*(a[1]-b[1])+.114*(a[2]-b[2]))
                 for a,b in zip(frames[0].crop(region).get_flattened_data(),frames[1].crop(region).get_flattened_data())]
    return sum(differences)/len(differences)


def select_automatic(image, display_mode='multicolour', crop_box=None, profiles=None, progress=None):
    """Choose framing before scoring settings, so blank/easy crops cannot win.

    By default, no saved profiles are loaded. Explicitly supplied profile data
    is matched by oriented pixels, never by filename. A manual crop overrides
    both supplied and detected geometry. Normal calls analyse source pixels.
    Optional progress callbacks run on the caller's thread and receive detached
    provisional previews; the final selection and exported pixels are unchanged.
    """
    display_size(display_mode)
    if progress is not None:
        progress({'stage':'framing','completed':0,'total':0})
    source=ImageOps.exif_transpose(image).convert('RGB')
    fingerprint=image_fingerprint(source)
    profiles={} if profiles is None else profiles
    if not isinstance(profiles,dict):
        profiles={}
    profile=profiles.get(fingerprint,{})
    if not isinstance(profile,dict):
        profile={}
    reviewed_box=None
    try:
        if profile.get('crop_box') is not None:
            reviewed_box=validate_crop(profile['crop_box'],source.size)
    except (TypeError,ValueError):
        profile={}
    if crop_box is not None:
        box=validate_crop(crop_box,source.size); framing='manual override'
    elif reviewed_box is not None:
        box=reviewed_box; framing='reviewed subject crop'
    else:
        box,framing=subject_crop(source)
    key=(fingerprint,display_mode,box,framing,json.dumps(profile,sort_keys=True))
    with _cache_lock:
        cached=_cache.get(key)
        if cached is not None:
            _cache.move_to_end(key)
            if progress is not None:
                progress({'stage':'render','completed':1,'total':1,'crop_box':box,
                          'preview':_copy_result(cached).preview})
            return _copy_result(cached)
    subject=source.crop(box)
    target,mask=frame_portrait(subject,fit='contain',size=display_size(display_mode))
    if display_mode=='multicolour':
        canvas=Image.new('RGB',(256,192));canvas.paste(target,(0,8));target=canvas
        canvas_mask=Image.new('L',(256,192));canvas_mask.paste(mask,(0,8));mask=canvas_mask
    region=mask.getbbox()
    if region is None:
        region=(0,8 if display_mode=='multicolour' else 0,256,192)
    stored=profile.get('settings',{})
    known=stored.get(display_mode) if isinstance(stored,dict) and (crop_box is None or box==reviewed_box) else None
    candidates=[]
    if isinstance(known,dict):
        try:
            preset=known['preset']
            if preset not in ('photo','studio','balanced','perceptual') or (display_mode=='gigascreen' and preset=='perceptual'):
                raise ValueError('Unsupported reviewed look')
            options=PhotoOptions(**(known.get('photo_options') or {})) if preset=='perceptual' else None
            giga=GigascreenOptions(known.get('gigascreen_flicker',.22)) if display_mode=='gigascreen' else None
            candidates=[(preset,options,giga)]
        except (KeyError,TypeError,ValueError):
            known=None
    if not candidates:
        if display_mode=='gigascreen':
            candidates=[(look,None,GigascreenOptions(penalty)) for look in ('photo','studio','balanced')
                        for penalty in (.18,.22,.24,.3)]
        else:
            candidates=[(look,None,None) for look in ('photo','studio','balanced')]
            candidates += [('perceptual',PhotoOptions(detail=detail),None) for detail in (0.,.6,1.)]
    results=[]
    best_preview=None
    best_quality=float('inf')
    if progress is not None:
        progress({'stage':'render','completed':0,'total':len(candidates),'crop_box':box})
    for number,(preset,options,giga) in enumerate(candidates,1):
        prepared=prepare_source_image(subject,'portrait','contain',1,None,preset,display_mode,options,giga)
        screen,preview=render_prepared(prepared,'portrait','Floyd-Steinberg',1,preset,display_mode)
        values=metrics(target,preview,region=region)
        quality=_quality(values)
        temporal=_temporal(preview.info['_gigascreen_frames'],region) if display_mode=='gigascreen' else 0.
        choice={'preset':preset,'photo_options':asdict(options) if options else None,
                'gigascreen_flicker':giga.flicker_penalty if giga else None,
                'quality_score':quality,'mean_luma_delta':temporal,'metrics':values}
        results.append((choice,prepared,screen,preview))
        if quality<best_quality:
            best_quality,best_preview=quality,preview
        if progress is not None:
            progress({'stage':'render','completed':number,'total':len(candidates),'crop_box':box,
                      'preview':best_preview.copy()})
    if display_mode=='gigascreen' and len(results)>1:
        best=min(r[0]['quality_score'] for r in results)
        static=min(r[0]['quality_score'] for r in results if r[0]['gigascreen_flicker']==.3)
        swing=max(r[0]['mean_luma_delta'] for r in results) or 1.
        for r in results:
            r[0]['score']=(((r[0]['quality_score']-best)/max(static-best,1e-9))**2+(r[0]['mean_luma_delta']/swing)**2)**.5
        low=min(r[0]['score'] for r in results)
        winner=min((r for r in results if r[0]['score']<=low*1.05+1e-12),key=lambda r:(r[0]['mean_luma_delta'],r[0]['quality_score']))
    else:
        winner=min(results,key=lambda r:r[0]['quality_score'])
    chosen,prepared,screen,preview=winner
    selection=dict(chosen,crop_box=box,content_box=region,fit='contain',display=display_mode,
                   framing=framing,source_size=source.size,source_fingerprint=fingerprint,
                   settings_origin='reviewed' if known else 'render comparison',
                   candidates=[r[0] for r in results])
    preview.info['_automatic_selection']=deepcopy(selection)
    result=AutomaticResult(prepared,screen,preview,selection)
    with _cache_lock:
        _cache[key]=_copy_result(result)
        _cache.move_to_end(key)
        while len(_cache)>8:
            _cache.popitem(last=False)
    return _copy_result(result)
