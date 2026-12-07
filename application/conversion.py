"""Shared preparation and rendering."""
from dataclasses import dataclass
from typing import Callable
from PIL import Image, ImageOps, ImageEnhance
from spectrum.encoding import WIDTH, HEIGHT, MULTICOLOUR_TOP, display_size
from strategies.colour import convert_color
from strategies.monochrome import convert_mono_display
from strategies.portrait import prepare_portrait, convert_portrait


def _prepare_basic(image, mode, fit, contrast, crop_box, portrait_preset,
                         display_mode='standard'):
    size = display_size(display_mode)
    im = image.convert('RGB')
    if crop_box is not None:
        im = im.crop(crop_box).resize(size, Image.Resampling.LANCZOS)
    elif fit == 'crop':
        im = ImageOps.fit(im, size, method=Image.Resampling.LANCZOS)
    elif fit == 'stretch':
        im = im.resize(size, Image.Resampling.LANCZOS)
    elif fit == 'contain':
        im.thumbnail(size, Image.Resampling.LANCZOS)
        canvas = Image.new('RGB', size)
        canvas.paste(im, ((size[0]-im.width)//2, (size[1]-im.height)//2))
        im = canvas
    else:
        raise ValueError('Unknown framing: ' + str(fit))
    if contrast != 1.0:
        im = ImageEnhance.Contrast(im).enhance(contrast)
    if display_mode == 'multicolour':
        canvas = Image.new('RGB', (WIDTH, HEIGHT))
        canvas.paste(im, (0, MULTICOLOUR_TOP))
        im = canvas
    return im

@dataclass(frozen=True)
class ConversionStrategy:
    """A preparation/rendering pair with the shared application call signatures."""
    prepare: Callable
    render: Callable


def _prepare_portrait(image, mode, fit, contrast, crop_box, portrait_preset, display_mode, photo_options=None):
    return prepare_portrait(image, crop_box, fit, portrait_preset, display_mode, photo_options)


def _colour(im, method, strength, look, display):
    return convert_color(im, method, strength, cell_height=2 if display == 'multicolour' else 8,
                         y_start=MULTICOLOUR_TOP if display == 'multicolour' else 0)


STRATEGIES = {
    'color': ConversionStrategy(_prepare_basic, _colour),
    'mono': ConversionStrategy(_prepare_basic, lambda im, method, strength, look, display:
                               convert_mono_display(im, method, strength, display)),
    'portrait': ConversionStrategy(_prepare_portrait, lambda im, method, strength, look, display:
                                   convert_portrait(im, look, display)),
}


def prepare_source_image(image, mode, fit, contrast, crop_box, portrait_preset,
                         display_mode='standard', photo_options=None, gigascreen_options=None):
    strategy = STRATEGIES['color' if mode == 'both' else mode]
    if display_mode == 'gigascreen':
        from gigascreen.options import GigascreenOptions
        options = gigascreen_options or GigascreenOptions()
        if mode == 'portrait':
            return prepare_portrait(image, crop_box, fit, portrait_preset, display_mode, photo_options, options)
        prepared = strategy.prepare(image, mode, fit, contrast, crop_box, portrait_preset, display_mode)
        prepared.info['_gigascreen_options'] = options
        return prepared
    if mode == 'portrait' and portrait_preset == 'perceptual':
        return strategy.prepare(image, mode, fit, contrast, crop_box, portrait_preset, display_mode, photo_options)
    return strategy.prepare(image, mode, fit, contrast, crop_box, portrait_preset, display_mode)


def render_prepared(im, variant, method, strength, portrait_preset='photo', display_mode='standard', gigascreen_options=None):
    display_size(display_mode)
    if display_mode == 'gigascreen':
        from gigascreen.conversion import convert_gigascreen
        if gigascreen_options is not None and gigascreen_options != im.info.get('_gigascreen_options'):
            if '_automatic_render' in im.info:
                raise ValueError('Prepare Automatic again for the selected Gigascreen options')
            im = im.copy()
            im.info['_gigascreen_options'] = gigascreen_options
        if variant != 'portrait':
            return convert_gigascreen(im, method, strength, monochrome=variant == 'mono')
    return STRATEGIES[variant].render(im, method, strength, portrait_preset, display_mode)
