"""Portrait strategy and Automatic selection."""
from functools import lru_cache
from PIL import Image
from spectrum.encoding import WIDTH, HEIGHT, MULTICOLOUR_TOP, display_size
from processing.presets import PORTRAIT_PRESETS
from processing.framing import frame_portrait
from processing.grading import grade_portrait
from processing.scoring import portrait_accuracy_score
from .colour import convert_color
from .monochrome import convert_mono_display


def prepare_portrait(image, crop_box=None, fit='crop', preset='photo', display_mode='standard', photo_options=None, gigascreen_options=None):
    if preset not in PORTRAIT_PRESETS:
        raise ValueError('Unknown portrait preset: ' + str(preset))
    size = display_size(display_mode)
    if display_mode == 'gigascreen':
        from gigascreen.options import GigascreenOptions
        gigascreen_options = gigascreen_options or GigascreenOptions()
        if preset == 'perceptual':
            raise ValueError('Perceptual photo currently supports Standard and Raster Multicolour only')
    framed, mask = frame_portrait(image, crop_box, fit, size)
    if display_mode == 'multicolour':
        canvas = Image.new('RGB', (WIDTH, HEIGHT))
        canvas.paste(framed, (0, MULTICOLOUR_TOP))
        canvas_mask = Image.new('L', (WIDTH, HEIGHT))
        canvas_mask.paste(mask if mask is not None else Image.new('L', size, 255),
                          (0, MULTICOLOUR_TOP))
        framed, mask = canvas, canvas_mask
    low_resolution = image.width * image.height < WIDTH * HEIGHT * 1.5
    if preset == 'perceptual':
        from processing.photo import PhotoOptions, prepare_photo
        return prepare_photo(framed, photo_options or PhotoOptions(), mask)
    if preset != 'auto':
        prepared = grade_portrait(framed, mask, preset, low_resolution)
        if display_mode == 'gigascreen':
            prepared.info['_gigascreen_options'] = gigascreen_options
        return prepared
    chosen, screen, preview, prepared, scores = automatic_portrait_cached(
        framed.tobytes(), mask.tobytes() if mask is not None else None, low_resolution, display_mode, gigascreen_options)
    prepared = prepared.copy()
    prepared.info['portrait_choice'] = chosen
    prepared.info['portrait_scores'] = dict(scores)
    prepared.info['_automatic_render'] = (screen, preview.copy())
    prepared.info['_automatic_display'] = display_mode
    return prepared


@lru_cache(maxsize=4)
def automatic_portrait_cached(pixels, mask_pixels, low_resolution, display_mode='standard', gigascreen_options=None):
    source = Image.frombytes('RGB', (WIDTH, HEIGHT), pixels)
    mask = Image.frombytes('L', (WIDTH, HEIGHT), mask_pixels) if mask_pixels is not None else None
    best, best_score, scores = None, float('inf'), []
    for key in PORTRAIT_PRESETS:
        if key in ('auto', 'perceptual'):
            continue
        try:
            prepared = grade_portrait(source.copy(), mask, key, low_resolution)
            if display_mode == 'gigascreen':
                prepared.info['_gigascreen_options'] = gigascreen_options
            screen, preview = convert_portrait(prepared, key, display_mode)
        except (OSError, ValueError):
            # Reference grading is optional; automatic still works without it.
            if key.startswith('reference'):
                continue
            raise
        score = portrait_accuracy_score(source, preview, mask)
        scores.append((key, score))
        if score < best_score:
            best_score = score
            best = (key, screen, preview, prepared)
    return (*best, tuple(scores))


def convert_portrait(im, preset='photo', display_mode='standard'):
    display_size(display_mode)
    def colour(*args, **kwargs):
        return convert_color(*args, **kwargs, cell_height=2 if display_mode == 'multicolour' else 8,
                             y_start=MULTICOLOUR_TOP if display_mode == 'multicolour' else 0)
    if preset not in PORTRAIT_PRESETS:
        raise ValueError('Unknown portrait preset: ' + str(preset))
    if preset == 'auto':
        if '_automatic_render' in im.info and im.info.get('_automatic_display', 'standard') != display_mode:
            raise ValueError('Prepare Automatic again for the selected display mode')
        if '_automatic_render' not in im.info:
            im = prepare_portrait(im, fit='stretch', preset='auto', display_mode=display_mode)
        screen, preview = im.info['_automatic_render']
        preview = preview.copy()
        preview.info['portrait_choice'] = im.info['portrait_choice']
        preview.info['portrait_scores'] = im.info['portrait_scores']
        return screen, preview
    if display_mode == 'gigascreen':
        if preset == 'perceptual':
            raise ValueError('Perceptual photo currently supports Standard and Raster Multicolour only')
        from gigascreen.conversion import convert_gigascreen
        return convert_gigascreen(im, 'Atkinson' if preset == 'mono-detail' else 'Floyd-Steinberg',
                                  .7 if preset.startswith('reference') else 1.0,
                                  monochrome=preset == 'mono-detail', warm_tones=preset == 'studio')
    if preset == 'perceptual':
        from .photographic import render_photographic
        return render_photographic(im, display_mode)
    if display_mode == 'multicolour' and preset != 'mono-detail':
        return convert_multicolour_portrait(im, warm_tones=preset == 'studio')
    if preset == 'photo':
        return colour(im, 'Floyd-Steinberg', 1.0, mixture=0.5,
                             chroma_penalty=0.04, serpentine=True, detail_weight=30.0)
    if preset == 'studio':
        return colour(im, 'Floyd-Steinberg', 1.0, mixture=.5,
                             chroma_penalty=.04, serpentine=True, detail_weight=30.0, warm_tones=True)
    if preset == 'balanced':
        return colour(im, 'Floyd-Steinberg', 1.0, mixture=.5,
                             chroma_penalty=.04, serpentine=True, detail_weight=30.0)
    if preset == 'mono-detail':
        return convert_mono_display(im, 'Atkinson', 1.0, display_mode)
    if preset.startswith('reference'):
        return colour(im, 'Floyd-Steinberg', 0.7, mixture=0.3)
    return colour(im, 'Floyd-Steinberg', 1.0)


def convert_multicolour_portrait(im, warm_tones=False):
    """Choose a deterministic 8x2 dither using the actual rendered image."""
    best, best_score = None, float('inf')
    for method in ('Floyd-Steinberg', 'Bayer 4x4'):
        screen, preview = convert_color(im, method, 1.0, mixture=1.0,
                                        chroma_penalty=.04, serpentine=True,
                                        warm_tones=warm_tones, cell_height=2, y_start=8)
        score = portrait_accuracy_score(im, preview)
        if score < best_score:
            preview.info['multicolour_dither'] = method
            best, best_score = (screen, preview), score
    return best
