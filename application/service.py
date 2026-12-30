"""Conversion file service."""
from pathlib import Path
import json
from PIL import Image, ImageOps
from spectrum.encoding import display_size
from exporters.providers import EXPORTERS
from .conversion import prepare_source_image, render_prepared
from .settings import load_folder_locations


def convert(path, outdir=None, mode=None, fit=None, contrast=1.0,
            dither=None, strength=1.0, crop_box=None, portrait_preset=None,
            display_mode='multicolour', machine=None, photo_options=None, gigascreen_options=None,
            automatic=None, use_profiles=False):
    """Export to the remembered folder, defaulting to automatic 128K raster.

    Explicit style/adjustment arguments select the manual path unless automatic
    is specified. A crop alone overrides framing while keeping automatic settings.
    Saved profiles are ignored unless the caller explicitly opts in.
    """
    display_size(display_mode)
    if automatic is None:
        automatic=(mode is None and fit is None and portrait_preset is None and dither is None
                   and contrast==1 and strength==1 and photo_options is None and gigascreen_options is None)
    if automatic and (mode not in (None,'portrait') or fit is not None or portrait_preset is not None
                      or dither is not None or contrast!=1 or strength!=1 or photo_options is not None or gigascreen_options is not None):
        raise ValueError('Automatic conversion chooses style and adjustments; disable it to supply manual settings')
    mode=mode or 'portrait';fit=fit or 'crop';portrait_preset=portrait_preset or 'photo'
    machine = ('48k' if display_mode == 'standard' else '128k') if machine is None else machine
    if gigascreen_options is not None and display_mode != 'gigascreen':
        raise ValueError('Gigascreen options require Gigascreen output mode')
    if photo_options is not None and not (mode == 'portrait' and portrait_preset == 'perceptual'):
        raise ValueError('Photo options require the perceptual portrait look')
    if mode not in ('portrait', 'color', 'mono', 'both'):
        raise ValueError('Unknown conversion mode: ' + str(mode))
    exporter = EXPORTERS[display_mode]
    exporter.validate(machine)
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)
    target = Path(outdir) if outdir else load_folder_locations()['output_dir']
    target.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as original:
        if automatic:
            from .automatic import select_automatic,load_profiles
            selected=select_automatic(original,display_mode,crop_box,profiles=load_profiles() if use_profiles else {})
            im=selected.prepared
            portrait_preset=selected.selection['preset']
            fit='contain';crop_box=selected.selection['crop_box']
        else:
            im = prepare_source_image(ImageOps.exif_transpose(original), mode, fit, contrast,
                                      crop_box, portrait_preset, display_mode, photo_options, gigascreen_options)
    outputs = []
    modes = ('color','mono') if mode == 'both' else (mode,)
    for variant in modes:
        method = dither or ('Floyd-Steinberg' if variant == 'mono' else 'Bayer 4x4')
        screen, preview = ((selected.screen,selected.preview) if automatic else
            render_prepared(im, variant, method, strength, portrait_preset, display_mode))
        stem = source.stem + ('_automatic' if automatic else '_' + variant)
        if not automatic and variant == 'portrait' and portrait_preset != 'photo':
            stem += '_' + portrait_preset
            if portrait_preset == 'perceptual' and im.info['_photo_options'].palette_algorithm == 'subcell':
                stem += '_subcell'
        chosen = portrait_preset
        fallback = (render_prepared(im, variant, method, strength, chosen)
                    if exporter.needs_fallback else None)
        effective_method = ('Atkinson' if chosen == 'mono-detail' else 'Floyd-Steinberg') if variant == 'portrait' else method
        effective_strength = (.7 if chosen.startswith('reference') else 1.0) if variant == 'portrait' else strength
        if display_mode == 'multicolour' and variant == 'portrait' and chosen != 'mono-detail':
            effective_method, effective_strength = preview.info['multicolour_dither'], 1.0
        context = {'mode': variant,
                   'portrait_preset': portrait_preset if variant == 'portrait' else None,
                   'fit': fit, 'crop_box': crop_box,
                   'contrast': 'preset-defined' if variant == 'portrait' else contrast,
                   'dither': effective_method, 'strength': effective_strength}
        if variant == 'portrait' and portrait_preset == 'perceptual':
            from dataclasses import asdict
            context['photo_options'] = asdict(im.info['_photo_options'])
            context['dither'] = preview.info['multicolour_dither']
        if display_mode == 'gigascreen':
            from dataclasses import asdict
            from gigascreen.options import GigascreenOptions
            context['gigascreen_options'] = asdict(im.info.get('_gigascreen_options') or GigascreenOptions())
            context['dither'] = preview.info['gigascreen_dither']
        if automatic:
            context['automatic']=selected.selection
            context['automatic_profiles_enabled']=bool(use_profiles)
        stem += exporter.suffix(machine)
        for extension, data in exporter.files(screen, preview, machine, context, fallback).items():
            dest = target/(stem+extension)
            dest.write_bytes(data)
            outputs.append(dest)
        if automatic:
            dest=target/(stem+'_settings.json')
            dest.write_text(json.dumps(dict(context,display=display_mode,machine=machine),indent=2)+'\n',encoding='utf-8')
            outputs.append(dest)
    return outputs
