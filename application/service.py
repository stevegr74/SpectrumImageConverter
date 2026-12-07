"""Conversion file service."""
from pathlib import Path
from PIL import Image, ImageOps
from spectrum.encoding import display_size
from exporters.providers import EXPORTERS
from .conversion import prepare_source_image, render_prepared


def convert(path, outdir=None, mode='both', fit='crop', contrast=1.0,
            dither=None, strength=1.0, crop_box=None, portrait_preset='photo',
            display_mode='standard', machine='48k', photo_options=None):
    display_size(display_mode)
    if photo_options is not None and not (mode == 'portrait' and portrait_preset == 'perceptual'):
        raise ValueError('Photo options require the perceptual portrait look')
    if mode not in ('portrait', 'color', 'mono', 'both'):
        raise ValueError('Unknown conversion mode: ' + str(mode))
    exporter = EXPORTERS[display_mode]
    exporter.validate(machine)
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)
    target = Path(outdir) if outdir else source.parent
    target.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as original:
        im = prepare_source_image(ImageOps.exif_transpose(original), mode, fit, contrast,
                                  crop_box, portrait_preset, display_mode, photo_options)
    outputs = []
    modes = ('color','mono') if mode == 'both' else (mode,)
    for variant in modes:
        method = dither or ('Floyd-Steinberg' if variant == 'mono' else 'Bayer 4x4')
        screen, preview = render_prepared(im, variant, method, strength, portrait_preset, display_mode)
        stem = source.stem + '_' + variant
        if variant == 'portrait' and portrait_preset != 'photo':
            stem += '_' + portrait_preset
            if portrait_preset == 'auto':
                stem += '_' + im.info['portrait_choice']
        chosen = im.info.get('portrait_choice', portrait_preset)
        fallback = (render_prepared(im, variant, method, strength, chosen)
                    if exporter.needs_fallback else None)
        effective_method = ('Atkinson' if chosen == 'mono-detail' else 'Floyd-Steinberg') if variant == 'portrait' else method
        effective_strength = (.7 if chosen.startswith('reference') else 1.0) if variant == 'portrait' else strength
        if exporter.needs_fallback and variant == 'portrait' and chosen != 'mono-detail':
            effective_method, effective_strength = preview.info['multicolour_dither'], 1.0
        context = {'mode': variant,
                   'portrait_preset': portrait_preset if variant == 'portrait' else None,
                   'automatic_choice': im.info.get('portrait_choice'),
                   'fit': fit, 'crop_box': crop_box,
                   'contrast': 'preset-defined' if variant == 'portrait' else contrast,
                   'dither': effective_method, 'strength': effective_strength}
        if variant == 'portrait' and portrait_preset == 'perceptual':
            from dataclasses import asdict
            context['photo_options'] = asdict(im.info['_photo_options'])
            context['dither'] = preview.info['multicolour_dither']
        stem += exporter.suffix(machine)
        for extension, data in exporter.files(screen, preview, machine, context, fallback).items():
            dest = target/(stem+extension)
            dest.write_bytes(data)
            outputs.append(dest)
    return outputs
