#!/usr/bin/env python3
"""Offline image -> genuine ZX Spectrum 48K .SNA/.SCR + PNG preview."""
import argparse
import glob
import json
from functools import lru_cache
from pathlib import Path
import sys

try:
    from PIL import Image, ImageOps, ImageEnhance, ImageTk, ImageFilter, ImageStat
except ImportError:
    sys.exit('Pillow is required. Install with: py -m pip install Pillow')

WIDTH, HEIGHT = 256, 192
DISPLAY_MODES = ('standard', 'multicolour')
MULTICOLOUR_TOP = 8
MULTICOLOUR_HEIGHT = 184

def display_size(display_mode):
    if display_mode not in DISPLAY_MODES:
        raise ValueError('Unknown display mode: ' + str(display_mode))
    return (WIDTH, MULTICOLOUR_HEIGHT if display_mode == 'multicolour' else HEIGHT)
# ZX Spectrum palette: two intensities of the 8 base colours, including black.
PALETTE = [(0, 0, 0), (0, 0, 205), (205, 0, 0), (205, 0, 205),
           (0, 205, 0), (0, 205, 205), (205, 205, 0), (205, 205, 205),
           (0, 0, 0), (0, 0, 255), (255, 0, 0), (255, 0, 255),
           (0, 255, 0), (0, 255, 255), (255, 255, 0), (255, 255, 255)]
DITHER_MODES = ('None', 'Bayer 2x2', 'Bayer 4x4', 'Bayer 8x8',
                'Floyd-Steinberg', 'Atkinson', 'Sierra Lite')

PORTRAIT_PRESETS = {
    'auto': ('Automatic (most accurate)', 'Compares available looks against the framed photo for colour, tone and detail; shows the chosen look.'),
    'photo': ('Preserve photo colours', 'Current look: original colour balance and exposure, with light sharpening.'),
    'studio': ('Natural / studio tones', 'Reduces false blue in warm skin, cleans near-white backgrounds and softens small JPEG noise.'),
    'balanced': ('Balanced indoor colours', 'Neutral-area white balance and restrained tonal correction; avoids colour casts from clothing.'),
    'mono-detail': ('Detailed monochrome', 'Automatic tonal correction and detail enhancement, with clean Atkinson black-and-white dithering.'),
    'reference': ('Reference - detailed', 'Reference-trained colour grading, with stronger facial and fabric detail.'),
    'reference-soft': ('Reference - soft', 'The same reference-trained colours with softer shading and no extra detail boost.'),
    'vivid': ('Vivid (original)', 'Earlier vivid look: white balance, autocontrast, saturation and strong sharpening.'),
    'equalised': ('Equalised (experimental)', 'Earlier histogram-equalised experiment: stronger tonal separation and altered colours.'),
}

@lru_cache(maxsize=1)
def reference_colour_filter():
    path = Path(__file__).with_name('portrait_colour_profile.json')
    try:
        with path.open(encoding='utf-8') as handle:
            profile = json.load(handle)
    except FileNotFoundError as exc:
        raise FileNotFoundError('Reference presets need portrait_colour_profile.json beside spectrum_converter.py') from exc
    return ImageFilter.Color3DLUT(profile['size'], profile['table'])


def bayer_matrix(size):
    matrix = [[0]]
    while len(matrix) < size:
        n = len(matrix)
        matrix = [[4*matrix[y%n][x%n] + ((0,2)[x//n] if y<n else (3,1)[x//n])
                   for x in range(2*n)] for y in range(2*n)]
    return matrix

BAYERS = {size: bayer_matrix(size) for size in (2,4,8)}
DIFFUSION = {
    'Floyd-Steinberg': ((1,0,7/16),(-1,1,3/16),(0,1,5/16),(1,1,1/16)),
    'Atkinson': ((1,0,1/8),(2,0,1/8),(-1,1,1/8),(0,1,1/8),(1,1,1/8),(0,2,1/8)),
    'Sierra Lite': ((1,0,2/4),(-1,1,1/4),(0,1,1/4)),
}

def dither_value(x, y, mode):
    if mode.startswith('Bayer'):
        size = int(mode.split()[1].split('x')[0])
        return (BAYERS[size][y%size][x%size]+0.5)/(size*size) - .5
    return 0.0



def load_image(path, fit, contrast, crop_box=None):
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert('RGB')
        if crop_box is not None:
            im = im.crop(crop_box).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        elif fit == 'stretch':
            im = im.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        elif fit == 'crop':
            im = ImageOps.fit(im, (WIDTH, HEIGHT), method=Image.Resampling.LANCZOS)
        else:
            im.thumbnail((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
            canvas = Image.new('RGB', (WIDTH, HEIGHT), (0, 0, 0))
            canvas.paste(im, ((WIDTH-im.width)//2, (HEIGHT-im.height)//2))
            im = canvas
        if contrast != 1.0:
            im = ImageEnhance.Contrast(im).enhance(contrast)
        return im


def frame_portrait(image, crop_box=None, fit='crop', size=(WIDTH, HEIGHT)):
    """Frame the source consistently for previews, exports and automatic scoring."""
    im = image.convert('RGB')
    content_mask = None
    if crop_box is not None:
        im = im.crop(crop_box).resize(size, Image.Resampling.LANCZOS)
    elif fit == 'crop':
        # A slight upward bias keeps heads in frame for portrait photographs.
        im = ImageOps.fit(im, size, method=Image.Resampling.LANCZOS,
                          centering=(0.5, 0.38))
    elif fit == 'contain':
        content_mask = ImageOps.pad(Image.new('L', im.size, 255), size,
                                    method=Image.Resampling.NEAREST, color=0)
        im = ImageOps.pad(im, size, method=Image.Resampling.LANCZOS,
                          color=(0, 0, 0))
    elif fit == 'stretch':
        im = im.resize(size, Image.Resampling.LANCZOS)
    else:
        raise ValueError('Unknown framing: ' + str(fit))
    return im, content_mask


def grade_portrait(im, content_mask, preset, low_resolution=False):
    if preset == 'photo':
        # Preserve the current photo look exactly.
        return im.filter(ImageFilter.UnsharpMask(radius=0.7, percent=100, threshold=2))
    if preset == 'studio':
        if low_resolution:
            im = im.filter(ImageFilter.MedianFilter(3))
        im = ImageEnhance.Contrast(im).enhance(1.04)
        im = im.filter(ImageFilter.UnsharpMask(radius=.6, percent=75, threshold=3))
        im.putdata([(255,255,255) if min(rgb) >= 242 and max(rgb)-min(rgb) <= 12 else rgb
                    for rgb in im.get_flattened_data()])
    elif preset == 'balanced':
        # Estimate illumination from bright near-neutral pixels. Whole-image
        # averages can mistake a red shirt or a coloured wall for a light cast.
        neutrals = [rgb for rgb in im.get_flattened_data()
                    if min(rgb) >= 100 and max(rgb)-min(rgb) <= 35 and sum(rgb) >= 420]
        if len(neutrals) >= 128:
            channels = [sorted(rgb[k] for rgb in neutrals) for k in range(3)]
            white = [values[len(values)//2] for values in channels]
            neutral = sum(white) / 3
            gains = [max(.92, min(1.1, neutral/max(1, v))) for v in white]
            im = Image.merge('RGB', tuple(band.point([min(255, round(v*gain)) for v in range(256)])
                                         for band, gain in zip(im.split(), gains)))
        histogram = ImageOps.grayscale(im).histogram(mask=content_mask)
        total = sum(histogram)
        def percentile(fraction):
            cumulative = 0
            for value, count in enumerate(histogram):
                cumulative += count
                if cumulative >= total*fraction:
                    return value
            return 255
        low, high = percentile(.005), percentile(.995)
        # Leave a full tonal range alone; gently expand genuinely flat images.
        if high-low >= 24 and (low > 12 or high < 245):
            gain = max(.95, min(1.15, 235/(high-low)))
            shift = max(-12, min(12, 10-low*gain))
            curve = [max(0, min(255, round(v*gain+shift))) for v in range(256)]
            im = im.point(curve*3)
        im = im.filter(ImageFilter.UnsharpMask(radius=.8, percent=100, threshold=2))
    elif preset == 'mono-detail':
        grey = ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=.5)
        grey = grey.point([round(255*(v/255)**.85) for v in range(256)])
        grey = grey.filter(ImageFilter.UnsharpMask(radius=3, percent=60, threshold=3))
        im = grey.filter(ImageFilter.UnsharpMask(radius=.7, percent=110, threshold=2)).convert('RGB')
    elif preset.startswith('reference'):
        grey = ImageOps.grayscale(im)
        detail = list(grey.get_flattened_data())
        smooth = list(grey.filter(ImageFilter.GaussianBlur(1.2)).get_flattened_data())
        im = ImageEnhance.Color(im.filter(reference_colour_filter())).enhance(1.25)
        if preset == 'reference':
            im.putdata([tuple(max(0, min(255, round(v + 3*(a-b)))) for v in rgb)
                        for rgb, a, b in zip(im.get_flattened_data(), detail, smooth)])
    elif preset == 'vivid':
        means = ImageStat.Stat(im).mean
        neutral = sum(means) / 3
        bands = [band.point([round(min(255, v * max(.75, min(1.5, neutral/max(1, mean)))))
                             for v in range(256)]) for band, mean in zip(im.split(), means)]
        im = ImageOps.autocontrast(Image.merge('RGB', bands), cutoff=1)
        im = ImageEnhance.Color(im).enhance(1.6)
        im = ImageEnhance.Contrast(im).enhance(1.15)
        im = im.filter(ImageFilter.UnsharpMask(radius=8, percent=100, threshold=3))
        im = im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=160, threshold=3))
    else:
        im = ImageOps.equalize(im)
    if content_mask is not None:
        # Grading must not colour the letterbox/pillarbox area.
        im = Image.composite(im, Image.new('RGB', (WIDTH, HEIGHT)), content_mask)
    return im

def prepare_portrait(image, crop_box=None, fit='crop', preset='photo', display_mode='standard'):
    if preset not in PORTRAIT_PRESETS:
        raise ValueError('Unknown portrait preset: ' + str(preset))
    size = display_size(display_mode)
    framed, mask = frame_portrait(image, crop_box, fit, size)
    if display_mode == 'multicolour':
        canvas = Image.new('RGB', (WIDTH, HEIGHT))
        canvas.paste(framed, (0, MULTICOLOUR_TOP))
        canvas_mask = Image.new('L', (WIDTH, HEIGHT))
        canvas_mask.paste(mask if mask is not None else Image.new('L', size, 255),
                          (0, MULTICOLOUR_TOP))
        framed, mask = canvas, canvas_mask
    low_resolution = image.width * image.height < WIDTH * HEIGHT * 1.5
    if preset != 'auto':
        return grade_portrait(framed, mask, preset, low_resolution)
    chosen, screen, preview, prepared, scores = automatic_portrait_cached(
        framed.tobytes(), mask.tobytes() if mask is not None else None, low_resolution, display_mode)
    prepared = prepared.copy()
    prepared.info['portrait_choice'] = chosen
    prepared.info['portrait_scores'] = dict(scores)
    prepared.info['_automatic_render'] = (screen, preview.copy())
    prepared.info['_automatic_display'] = display_mode
    return prepared


def portrait_accuracy_score(source, preview, mask=None):
    """Lower is better. Smooth away dithering, then compare colour/tone/edges."""
    from PIL import ImageChops
    source_soft = source.filter(ImageFilter.GaussianBlur(1.1))
    preview_soft = preview.filter(ImageFilter.GaussianBlur(1.1))
    channels = ImageStat.Stat(ImageChops.difference(source_soft, preview_soft), mask).mean
    colour = .3*channels[0] + .5*channels[1] + .2*channels[2]
    source_grey, preview_grey = ImageOps.grayscale(source_soft), ImageOps.grayscale(preview_soft)
    tone = ImageStat.Stat(ImageChops.difference(source_grey, preview_grey), mask).mean[0]
    source_edges = source_grey.filter(ImageFilter.FIND_EDGES)
    preview_edges = preview_grey.filter(ImageFilter.FIND_EDGES)
    detail = ImageStat.Stat(ImageChops.difference(source_edges, preview_edges), mask).mean[0]
    return .65*colour + .2*tone + .15*detail


@lru_cache(maxsize=4)
def automatic_portrait_cached(pixels, mask_pixels, low_resolution, display_mode='standard'):
    source = Image.frombytes('RGB', (WIDTH, HEIGHT), pixels)
    mask = Image.frombytes('L', (WIDTH, HEIGHT), mask_pixels) if mask_pixels is not None else None
    best, best_score, scores = None, float('inf'), []
    for key in PORTRAIT_PRESETS:
        if key == 'auto':
            continue
        try:
            prepared = grade_portrait(source.copy(), mask, key, low_resolution)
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


def dist(c, p):
    # Weighted RGB error emphasizing green/luminance perception.
    return 3*(c[0]-p[0])**2 + 5*(c[1]-p[1])**2 + 2*(c[2]-p[2])**2


@lru_cache(maxsize=8192)
def select_colour_pair(colors, mixture, chroma_penalty, detail_weight, warm_tones):
    distance = [[dist(c, p) for p in PALETTE] for c in colors]
    luminances = [.299*c[0]+.587*c[1]+.114*c[2] for c in colors]
    best_score = float('inf')
    best_pair = (0, 7)
    warm = (warm_tones and sum(r >= g >= b and r-b >= 12 and r-g <= 60 and b >= 35
                                   for r,g,b in colors) >= max(1, len(colors)//4))
    for bright in (0, 1):
        indexes = [0] + list(range(1+bright*8, 8+bright*8))
        for ia, a in enumerate(indexes):
            for b in indexes[ia:]:
                if warm and (a % 8 not in (0,2,6,7) or b % 8 not in (0,2,6,7)):
                    continue
                # Dithering can reproduce intermediate colours, not just endpoints.
                # Penalise chromatic noise so skin/neutral areas avoid
                # conspicuous mixtures of complementary colours.
                if mixture and a != b:
                    length = dist(PALETTE[a], PALETTE[b])
                    delta = [PALETTE[b][k]-PALETTE[a][k] for k in range(3)]
                    luminance_delta = .3*delta[0] + .5*delta[1] + .2*delta[2]
                    chroma = max(0, length - 10*luminance_delta*luminance_delta)
                    score = 0.0
                    for ds in distance:
                        dot = (ds[a] - ds[b] + length) / 2
                        residual = (ds[a] if dot <= 0 else ds[b] if dot >= length
                                    else max(0, ds[a] - dot * dot / length))
                        fraction = max(0, min(1, dot / length))
                        score += ((1-mixture)*min(ds[a], ds[b]) + mixture*residual
                                  + chroma_penalty * fraction*(1-fraction)*chroma)
                else:
                    score = sum(min(ds[a], ds[b]) for ds in distance)
                # Keep dark eyes/hair and highlights representable by the pair.
                if detail_weight:
                    la = sum(w*v for w,v in zip((.299,.587,.114), PALETTE[a]))
                    lb = sum(w*v for w,v in zip((.299,.587,.114), PALETTE[b]))
                    low, high = min(la, lb), max(la, lb)
                    score += detail_weight * sum(max(0, low-v, v-high)**2 for v in luminances)
                if score < best_score:
                    best_score, best_pair = score, (a, b)
    return best_pair


def convert_color(im, dither='Bayer 4x4', strength=0.7, mixture=0.0, chroma_penalty=0.0, serpentine=False, detail_weight=0.0, warm_tones=False, cell_height=8, y_start=0):
    if cell_height not in (2, 8) or y_start < 0 or y_start >= HEIGHT or (HEIGHT-y_start) % cell_height:
        raise ValueError('Invalid attribute-cell geometry')
    pix = im.load()
    out = Image.new('RGB', (WIDTH, HEIGHT))
    preview = out.load()
    bitmap = bytearray(6144)
    attrs = bytearray(32*((HEIGHT-y_start)//cell_height))
    for cy in range((HEIGHT-y_start)//cell_height):
        for cx in range(32):
            colors = [pix[cx*8+xx, y_start+cy*cell_height+yy]
                      for yy in range(cell_height) for xx in range(8)]
            best_pair = select_colour_pair(tuple(colors), mixture, chroma_penalty,
                                           detail_weight, warm_tones)
            a, b = best_pair
            bright = int(a >= 8 or b >= 8)
            a %= 8
            b %= 8
            actual_a = a + (8 if bright else 0)
            actual_b = b + (8 if bright else 0)
            n_b = sum(dist(c, PALETTE[actual_b]) < dist(c, PALETTE[actual_a]) for c in colors)
            paper, ink = (a, b) if n_b <= len(colors)//2 else (b, a)
            pcol = PALETTE[paper + (8 if bright else 0)]
            icol = PALETTE[ink + (8 if bright else 0)]
            attrs[cy*32+cx] = (bright<<6) | (paper<<3) | ink
            # In raster mode diffuse continuously after all cell palettes are known.
            if cell_height == 2 and dither in DIFFUSION:
                continue
            # Standard mode retains its original cell-local diffusion.
            work = [list(map(float, c)) for c in colors]
            for yy in range(cell_height):
                y = y_start+cy*cell_height+yy
                zbyte = 0
                direction = -1 if serpentine and yy % 2 else 1
                for xx in (range(7, -1, -1) if direction == -1 else range(8)):
                    x = cx*8+xx
                    i = yy*8+xx
                    c = work[i]
                    if dither.startswith('Bayer') and paper != ink:
                        d = dither_value(x,y,dither) * strength
                        c = [max(0,min(255,c[k] + d*(icol[k]-pcol[k]))) for k in range(3)]
                    bit = dist(c, icol) < dist(c, pcol)
                    new = icol if bit else pcol
                    zbyte |= int(bit) << (7-xx)
                    preview[x,y] = new
                    if dither in DIFFUSION:
                        error = [strength*(work[i][k]-new[k]) for k in range(3)]
                        for dx,dy,weight in DIFFUSION[dither]:
                            nx,ny = xx+dx*direction,yy+dy
                            if 0 <= nx < 8 and 0 <= ny < cell_height:
                                j = ny*8+nx
                                for k in range(3): work[j][k] += error[k]*weight
                bitmap[spectrum_offset(cx,y)] = zbyte
    if cell_height == 2 and dither in DIFFUSION:
        work = [list(map(float, rgb)) for rgb in im.get_flattened_data()]
        for y in range(y_start, HEIGHT):
            direction = -1 if serpentine and y % 2 else 1
            for x in (range(WIDTH-1, -1, -1) if direction < 0 else range(WIDTH)):
                attr = attrs[((y-y_start)//2)*32+x//8]
                bright = 8 if attr & 64 else 0
                paper, ink = PALETTE[((attr >> 3) & 7)+bright], PALETTE[(attr & 7)+bright]
                i = y*WIDTH+x
                value = work[i]
                bit = dist(value, ink) < dist(value, paper)
                new = ink if bit else paper
                preview[x, y] = new
                if bit:
                    bitmap[spectrum_offset(x//8, y)] |= 128 >> (x % 8)
                for dx, dy, weight in DIFFUSION[dither]:
                    nx, ny = x+dx*direction, y+dy
                    if 0 <= nx < WIDTH and ny < HEIGHT:
                        for k in range(3):
                            work[ny*WIDTH+nx][k] += strength*(value[k]-new[k])*weight
    return bytes(bitmap+attrs), out


def spectrum_offset(xbyte, y):
    return ((y & 0xC0)<<5) | ((y & 0x07)<<8) | ((y & 0x38)<<2) | xbyte


def convert_mono(im, dither='Floyd-Steinberg', strength=1.0):
    grey = list(ImageOps.grayscale(im).get_flattened_data())
    work = [float(v) for v in grey]
    bitmap = bytearray(6144)
    attrs = bytes([0x47]*768)
    out = Image.new('RGB', (WIDTH, HEIGHT))
    outpix = out.load()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            i = y*WIDTH+x
            old = work[i]
            threshold = 128
            if dither.startswith('Bayer'):
                threshold += dither_value(x,y,dither)*255*strength
            ink = old >= threshold
            new = 255 if ink else 0
            outpix[x,y] = (new,new,new)
            if ink:
                bitmap[spectrum_offset(x//8, y)] |= 1 << (7-x%8)
            if dither in DIFFUSION:
                error = (old-new)*strength
                for dx,dy,weight in DIFFUSION[dither]:
                    nx,ny = x+dx,y+dy
                    if 0 <= nx < WIDTH and 0 <= ny < HEIGHT:
                        work[ny*WIDTH+nx] += error*weight
    return bytes(bitmap+attrs), out

def convert_mono_display(im, dither, strength, display_mode='standard'):
    display_size(display_mode)
    screen, preview = convert_mono(im, dither, strength)
    if display_mode == 'multicolour':
        return screen[:6144] + bytes([0x47])*2944, preview
    return screen, preview


def prepare_source_image(image, mode, fit, contrast, crop_box, portrait_preset,
                         display_mode='standard'):
    if mode == 'portrait':
        return prepare_portrait(image, crop_box, fit, portrait_preset, display_mode)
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


def render_prepared(im, variant, method, strength, portrait_preset='photo',
                    display_mode='standard'):
    display_size(display_mode)
    if variant == 'portrait':
        return convert_portrait(im, portrait_preset, display_mode)
    if variant == 'mono':
        return convert_mono_display(im, method, strength, display_mode)
    return convert_color(im, method, strength,
                         cell_height=2 if display_mode == 'multicolour' else 8,
                         y_start=MULTICOLOUR_TOP if display_mode == 'multicolour' else 0)


def make_sna(screen):
    """48K snapshot: 27-byte registers followed by RAM at $4000..$FFFF.

    On a 48K SNA, PC must be on the emulated Z80 stack. SP points to it.
    We place JP $8000 at $8000 and push $8000 at $FF00.
    """
    assert len(screen) == 6912
    ram = bytearray(49152)
    ram[:6912] = screen
    ram[0x8000-0x4000:0x8003-0x4000] = b'\xC3\x00\x80'
    ram[0xFF00-0x4000:0xFF02-0x4000] = b'\x00\x80'
    head = bytearray(27)
    # I, HL', DE', BC', AF', HL, DE, BC, IY, IX, IFF2, R, AF, SP, IM, BORDER
    head[19] = 0  # disabled interrupts
    head[23:25] = (0xFF00).to_bytes(2, 'little')
    head[25] = 1  # interrupt mode 1
    head[26] = 0  # black border
    return bytes(head+ram)


def convert(path, outdir=None, mode='both', fit='crop', contrast=1.0,
            dither=None, strength=1.0, crop_box=None, portrait_preset='photo',
            display_mode='standard', machine='48k'):
    display_size(display_mode)
    if mode not in ('portrait', 'color', 'mono', 'both'):
        raise ValueError('Unknown conversion mode: ' + str(mode))
    if machine not in ('48k', '128k') or (display_mode == 'standard' and machine != '48k'):
        raise ValueError('Standard snapshots use 48k; multicolour supports 48k or 128k PAL')
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)
    target = Path(outdir) if outdir else source.parent
    target.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as original:
        im = prepare_source_image(ImageOps.exif_transpose(original), mode, fit, contrast,
                                  crop_box, portrait_preset, display_mode)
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
        if display_mode == 'multicolour':
            from multicolour import export_files
            chosen = im.info.get('portrait_choice', portrait_preset)
            fallback, fallback_preview = render_prepared(im, variant, method, strength, chosen)
            stem += '_multicolour_' + machine
            effective_method = ('Atkinson' if chosen == 'mono-detail' else 'Floyd-Steinberg') if variant == 'portrait' else method
            effective_strength = (.7 if chosen.startswith('reference') else 1.0) if variant == 'portrait' else strength
            if variant == 'portrait' and chosen != 'mono-detail':
                effective_method = preview.info['multicolour_dither']
                effective_strength = 1.0
            files = export_files(screen, preview, fallback, fallback_preview, machine,
                                 {'mode': variant, 'portrait_preset': portrait_preset if variant == 'portrait' else None,
                                  'automatic_choice': im.info.get('portrait_choice'),
                                  'fit': fit, 'crop_box': crop_box,
                                  'contrast': 'preset-defined' if variant == 'portrait' else contrast,
                                  'dither': effective_method, 'strength': effective_strength})
            for extension, data in files.items():
                dest = target/(stem+extension)
                dest.write_bytes(data)
                outputs.append(dest)
            continue
        for extension, data in (('.scr', screen), ('.sna', make_sna(screen))):
            dest = target / (stem+extension)
            dest.write_bytes(data)
            outputs.append(dest)
        png = target / (stem+'_preview.png')
        preview.resize((768,576),Image.Resampling.NEAREST).save(png)
        outputs.append(png)
    return outputs


def load_folder_locations(app_dir=None):
    base = Path(app_dir) if app_dir is not None else Path(__file__).resolve().parent
    defaults = {'input_dir': base/'Input', 'output_dir': base/'Output'}
    try:
        data = json.loads((base/'converter_settings.json').read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    locations = {}
    for key, fallback in defaults.items():
        value = data.get(key)
        candidate = Path(value) if isinstance(value, str) and value.strip() else fallback
        if not candidate.is_absolute():
            candidate = base/candidate
        locations[key] = candidate if candidate.is_dir() else fallback if fallback.is_dir() else base
    return locations


def save_folder_locations(input_dir, output_dir, app_dir=None):
    base = (Path(app_dir) if app_dir is not None else Path(__file__).resolve().parent).resolve()
    data = {}
    for key, value in (('input_dir', input_dir), ('output_dir', output_dir)):
        location = Path(value).resolve()
        try:
            data[key] = str(location.relative_to(base))
        except ValueError:
            data[key] = str(location)
    target = base/'converter_settings.json'
    temporary = base/'converter_settings.json.tmp'
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    temporary.replace(target)


def gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from concurrent.futures import ThreadPoolExecutor

    root = tk.Tk()
    root.title('Spectrum Image Converter')
    root.geometry(f'{min(1360, root.winfo_screenwidth()-60)}x{min(850, root.winfo_screenheight()-80)}')
    root.minsize(1060, 700)
    root.configure(bg='#f3f5f8')
    style = ttk.Style(root)
    if 'clam' in style.theme_names():
        style.theme_use('clam')
    style.configure('.', font=('Segoe UI', 10))
    style.configure('TFrame', background='#f3f5f8')
    style.configure('TLabel', background='#f3f5f8', foreground='#243247')
    style.configure('Card.TFrame', background='white')
    style.configure('Card.TLabel', background='white')
    style.configure('Disabled.TLabel', foreground='#8b96a6', background='white')
    style.map('TCombobox', foreground=[('disabled', '#8b96a6')],
              fieldbackground=[('disabled', '#edf0f4'), ('readonly', 'white')])
    style.configure('Muted.TLabel', foreground='#65748b', background='white', font=('Segoe UI', 9))
    style.configure('Title.TLabel', font=('Segoe UI', 20, 'bold'))
    style.configure('Section.TLabel', font=('Segoe UI', 11, 'bold'), background='white')
    style.configure('TCheckbutton', background='white')
    style.configure('TButton', padding=(12, 7))
    style.configure('Primary.TButton', foreground='white', background='#2159a8', padding=(18, 9))
    style.map('Primary.TButton', background=[('disabled', '#b5c1d1'), ('active', '#184783')])

    modes = {'Portrait': 'portrait', 'Colour': 'color',
             'Monochrome': 'mono', 'Colour + monochrome': 'both'}
    display_labels = {'Standard (8x8)': 'standard', 'Raster Multicolour (8x2)': 'multicolour'}
    machine_labels = {'48K PAL': '48k', '128K PAL': '128k'}
    display = tk.StringVar(value='Standard (8x8)')
    machine_target = tk.StringVar(value='48K PAL')
    display_hint = tk.StringVar()
    fits = {'Crop to fill': 'crop', 'Fit whole image': 'contain', 'Stretch to fill': 'stretch'}
    mode = tk.StringVar(value='Portrait')
    preset_labels = {label: key for key, (label, hint) in PORTRAIT_PRESETS.items()}
    portrait_preset = tk.StringVar(value=PORTRAIT_PRESETS['photo'][0])
    fit = tk.StringVar(value='Crop to fill')
    dither = tk.StringVar(value='Floyd-Steinberg')
    strength = tk.DoubleVar(value=100)
    contrast = tk.DoubleVar(value=1.0)
    manual = tk.BooleanVar(value=False)
    auto = tk.BooleanVar(value=True)
    preview_style = tk.StringVar(value='Colour')
    filename = tk.StringVar(value='Choose a photo to get started')
    locations = load_folder_locations()
    input_path = locations['input_dir']
    destination = tk.StringVar(value=str(locations['output_dir']))
    status = tk.StringVar(value='Open an image to begin.')
    preview_status = tk.StringVar(value='No image loaded')
    mode_hint = tk.StringVar()
    frame_hint = tk.StringVar()
    strength_text = tk.StringVar()
    contrast_text = tk.StringVar()
    image = None
    source_path = None
    output_path = locations['output_dir']
    crop = None
    drag = None
    scale = 1.0
    offset = (0, 0)
    source_photo = None
    preview_photo = None
    preview_image = None
    revision = 0
    rendered_revision = -1
    debounce = None
    pending = None
    future = None
    future_revision = None
    closed = False
    exporting = False
    export_future = None
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='spectrum-preview')

    def active_size():
        return display_size(display_labels[display.get()])

    def crop_box():
        return tuple(round(v) for v in crop) if manual.get() and crop else None

    def settings():
        return (modes[mode.get()], fits[fit.get()], contrast.get(), dither.get(),
                strength.get()/100, crop_box(), preview_style.get(), preset_labels[portrait_preset.get()], display_labels[display.get()])

    def render(im, values):
        variant, framing, adjustment, method, amount, box, which, look, screen_mode = values
        prepared = prepare_source_image(im, variant, framing, adjustment, box, look, screen_mode)
        selected = ('mono' if which == 'Monochrome' else 'color') if variant == 'both' else variant
        return render_prepared(prepared, selected, method, amount, look, screen_mode)[1]

    def set_enabled(widget, enabled, readonly=False):
        widget.configure(state=('readonly' if readonly else 'normal') if enabled else 'disabled')

    def update_controls():
        native = display_labels[display.get()] == 'multicolour'
        target_frame.grid() if native else target_frame.grid_remove()
        set_enabled(machine_picker, native, True)
        display_hint.set('Powered by NIRVANA+ | 256 x 184; top 8 lines reserved.'
                         if native else '256 x 192; two colours per 8 x 8 cell.')
        export_button.configure(text='Export SNA + developer pack' if native else 'Export .SNA + .SCR + PNG')
        portrait = modes[mode.get()] == 'portrait'
        set_enabled(preset_picker, portrait, True)
        if portrait:
            preset_frame.grid()
        else:
            preset_frame.grid_remove()
        for widget in adjustment_widgets:
            widget.grid_remove() if portrait else widget.grid()
        set_enabled(dither_picker, not portrait, True)
        set_enabled(strength_slider, not portrait and dither.get() != 'None')
        set_enabled(contrast_slider, not portrait)
        dither_label.configure(style='Disabled.TLabel' if portrait else 'Card.TLabel')
        strength_label.configure(style='Disabled.TLabel' if portrait or dither.get() == 'None' else 'Card.TLabel')
        contrast_label.configure(style='Disabled.TLabel' if portrait else 'Card.TLabel')
        strength_text.set('Automatic' if portrait else 'Off' if dither.get() == 'None' else f'{strength.get():.0f}%')
        contrast_text.set('Automatic' if portrait else f'{contrast.get():.2f} x')
        set_enabled(fit_picker, not manual.get(), True)
        set_enabled(manual_check, image is not None)
        set_enabled(reset_button, image is not None and manual.get())
        set_enabled(update_button, image is not None and not exporting and not auto.get())
        set_enabled(export_button, image is not None and not exporting)
        set_enabled(preview_picker, modes[mode.get()] == 'both', True)
        if modes[mode.get()] == 'both':
            preview_picker.grid()
        else:
            preview_picker.grid_remove()
        mode_hint.set(PORTRAIT_PRESETS[preset_labels[portrait_preset.get()]][1] if portrait
                      else 'Adjust dithering and contrast below. Both versions are exported.' if modes[mode.get()] == 'both'
                      else 'Adjust dithering and contrast below.')
        frame_hint.set('Drag inside the green rectangle to move it; drag outside to draw a crop matching the selected display.' if manual.get()
                       else {'crop': 'Fills the screen without stretching; trims the edges.',
                             'contain': 'Keeps the complete photo and its shape; adds black bars.',
                             'stretch': 'Keeps the complete photo; changes its shape to fill the screen.'}[fits[fit.get()]])

    def draw_source(event=None):
        nonlocal source_photo, scale, offset
        source_canvas.delete('all')
        width, height = source_canvas.winfo_width(), source_canvas.winfo_height()
        if image is None:
            source_canvas.create_text(width/2, height/2, text='Open an image\nto see the source',
                                      fill='#91a0b6', font=('Segoe UI', 13), justify='center')
            return
        scale = min(max(1, width-24)/image.width, max(1, height-24)/image.height)
        sw, sh = max(1, round(image.width*scale)), max(1, round(image.height*scale))
        offset = ((width-sw)/2, (height-sh)/2)
        source_photo = ImageTk.PhotoImage(image.resize((sw, sh), Image.Resampling.LANCZOS))
        source_canvas.create_image(*offset, image=source_photo, anchor='nw')
        box = crop if manual.get() else None
        if box is None and fits[fit.get()] == 'crop':
            w, h = image.size
            ratio = active_size()[0]/active_size()[1]
            cw, ch = min(w, h*ratio), min(h, w/ratio)
            bias = .38 if modes[mode.get()] == 'portrait' else .5
            box = ((w-cw)/2, (h-ch)*bias, (w+cw)/2, (h-ch)*bias+ch)
        if box:
            x0, y0, x1, y1 = box
            color = '#47ee9d' if manual.get() else '#74b9ff'
            source_canvas.create_rectangle(offset[0]+x0*scale, offset[1]+y0*scale,
                offset[0]+x1*scale, offset[1]+y1*scale, outline=color, width=2, dash=(7, 4))

    def draw_preview(event=None):
        nonlocal preview_photo
        preview_canvas.delete('all')
        w, h = preview_canvas.winfo_width(), preview_canvas.winfo_height()
        if preview_image is None:
            preview_canvas.create_text(w/2, h/2, text='Your Spectrum preview\nwill appear here',
                                       fill='#91a0b6', font=('Segoe UI', 13), justify='center')
            return
        factor = max(0.1, min(4, max(1,w-20)/WIDTH, max(1,h-20)/HEIGHT))
        preview_photo = ImageTk.PhotoImage(preview_image.resize(
            (max(1,round(WIDTH*factor)), max(1,round(HEIGHT*factor))), Image.Resampling.NEAREST))
        preview_canvas.create_image(w/2, h/2, image=preview_photo)

    def start_pending():
        nonlocal future, future_revision, pending
        if closed or exporting or future is not None or pending is None:
            return
        future_revision, im, values = pending
        pending = None
        future = executor.submit(render, im, values)
        preview_status.set('Automatic: comparing looks...' if modes[mode.get()] == 'portrait' and preset_labels[portrait_preset.get()] == 'auto' else 'Rendering preview...')
        status.set('Rendering locally. You can keep adjusting the controls.')

    def request_preview():
        nonlocal debounce, pending
        debounce = None
        if image is None or closed:
            return
        pending = (revision, image.copy(), settings())
        start_pending()

    def cancel_debounce():
        nonlocal debounce
        if debounce is not None:
            root.after_cancel(debounce)
            debounce = None

    def settings_changed(*args):
        nonlocal revision, pending, debounce
        revision += 1
        pending = None
        cancel_debounce()
        update_controls()
        draw_source()
        if image is not None:
            preview_status.set('Preview out of date')
            if auto.get():
                debounce = root.after(400, request_preview)
                status.set('Preview will update when you finish adjusting.')
            else:
                status.set('Settings changed. Click Update preview to see the result.')

    def display_changed(*args):
        nonlocal crop
        if image is not None and crop is not None:
            x0,y0,x1,y1 = crop
            ratio = active_size()[0]/active_size()[1]
            width = min(x1-x0, (y1-y0)*ratio)
            height = width/ratio
            cx,cy = (x0+x1)/2,(y0+y1)/2
            crop = clamp_box((cx-width/2,cy-height/2,cx+width/2,cy+height/2))
        settings_changed()

    def auto_changed():
        nonlocal pending
        update_controls()
        cancel_debounce()
        if auto.get() and image is not None and rendered_revision != revision:
            request_preview()
        elif not auto.get():
            pending = None
            if rendered_revision != revision and image is not None:
                preview_status.set('Preview out of date')
                status.set('Auto update is off. Click Update preview after making changes.')

    def manual_update():
        if auto.get() or image is None or exporting:
            return
        cancel_debounce()
        request_preview()

    def poll():
        nonlocal future, rendered_revision, preview_image, exporting, export_future
        if closed:
            return
        if future is not None and future.done():
            completed, completed_revision = future, future_revision
            future = None
            try:
                result = completed.result()
                if completed_revision == revision:
                    preview_image = result
                    rendered_revision = completed_revision
                    draw_preview()
                    choice = result.info.get('portrait_choice')
                    preview_status.set('Automatic chose: ' + PORTRAIT_PRESETS[choice][0] if choice else 'Preview up to date')
                    if not exporting:
                        status.set(('Automatic selected ' + PORTRAIT_PRESETS[choice][0] + '. ' if choice else '')
                                   + ('Ready to export multicolour SNA, IFL, previews and developer pack.'
                                      if display_labels[display.get()] == 'multicolour'
                                      else 'Ready to export .SNA, .SCR and PNG files.'))
            except Exception as exc:
                if completed_revision == revision:
                    preview_status.set('Preview failed')
                    status.set(f'Preview failed: {exc}. Click Update preview to retry.')
            start_pending()
        if export_future is not None and export_future.done():
            completed_export = export_future
            export_future = None
            exporting = False
            update_controls()
            try:
                paths = completed_export.result()
                status.set(f'Exported {len(paths)} files to {paths[0].parent}')
                messagebox.showinfo('Export complete', 'Saved to:\n'+str(paths[0].parent)+'\n\n'+
                                    '\n'.join(p.name for p in paths), parent=root)
            except Exception as exc:
                status.set('Export failed.')
                messagebox.showerror('Export failed', str(exc), parent=root)
            if auto.get() and rendered_revision != revision:
                request_preview()
        root.after(60, poll)

    def reset_crop(notify=True):
        nonlocal crop
        if image is None:
            return
        w, h = image.size
        ratio = active_size()[0]/active_size()[1]
        cw, ch = min(w, h*ratio), min(h, w/ratio)
        crop = ((w-cw)/2, (h-ch)/2, (w+cw)/2, (h+ch)/2)
        if notify:
            settings_changed()
        else:
            draw_source()

    def position(event):
        return (max(0, min(image.width, (event.x-offset[0])/scale)),
                max(0, min(image.height, (event.y-offset[1])/scale)))

    def clamp_box(box):
        x0, y0, x1, y1 = box
        w, h = min(image.width, x1-x0), min(image.height, y1-y0)
        x0, y0 = max(0, min(image.width-w, x0)), max(0, min(image.height-h, y0))
        return (x0, y0, x0+w, y0+h)

    def crop_down(event):
        nonlocal drag
        if image is None or not manual.get():
            return
        x, y = position(event)
        kind = 'move' if crop and crop[0] <= x <= crop[2] and crop[1] <= y <= crop[3] else 'new'
        drag = (kind, x, y, crop)

    def crop_move(event):
        nonlocal crop
        if drag is None or image is None or not manual.get():
            return
        kind, sx, sy, old = drag
        x, y = position(event)
        if kind == 'move':
            dx, dy = x-sx, y-sy
            crop = clamp_box((old[0]+dx, old[1]+dy, old[2]+dx, old[3]+dy))
        else:
            ratio = active_size()[0]/active_size()[1]
            width = min(abs(x-sx), abs(y-sy)*ratio)
            if width < 2:
                return
            height = width/ratio
            x0, y0 = sx if x >= sx else sx-width, sy if y >= sy else sy-height
            crop = clamp_box((x0, y0, x0+width, y0+height))
        settings_changed()

    def crop_up(event):
        nonlocal drag
        drag = None

    def open_image():
        nonlocal image, source_path, preview_image, drag, input_path
        path = filedialog.askopenfilename(title='Open an image', initialdir=str(input_path), filetypes=[
            ('Images', '*.jpg *.jpeg *.png *.bmp *.webp *.gif'), ('All files', '*.*')])
        if not path:
            return
        try:
            with Image.open(path) as original:
                loaded = ImageOps.exif_transpose(original).convert('RGB')
            image, source_path, drag = loaded, Path(path), None
            filename.set(f'{source_path.name}  |  {image.width} x {image.height}')
            preview_image = None
            draw_preview()
            reset_crop(False)
            settings_changed()
            input_path = source_path.parent
            remember_locations()
        except Exception as exc:
            messagebox.showerror('Cannot open image', str(exc), parent=root)

    def remember_locations():
        try:
            save_folder_locations(input_path, output_path)
        except OSError as exc:
            status.set(f'Folders could not be remembered: {exc}')

    def choose_output():
        nonlocal output_path
        path = filedialog.askdirectory(title='Choose export folder', initialdir=str(output_path))
        if path:
            output_path = Path(path)
            destination.set(str(output_path))
            remember_locations()

    def export():
        nonlocal exporting, pending, export_future
        if image is None or exporting:
            return
        exporting = True
        cancel_debounce()
        pending = None
        update_controls()
        status.set('Exporting picture files in the background...')
        export_future = executor.submit(convert, source_path, output_path,
            modes[mode.get()], fits[fit.get()], contrast.get(), dither.get(),
            strength.get()/100, crop_box(), portrait_preset=preset_labels[portrait_preset.get()],
            display_mode=display_labels[display.get()],
            machine=machine_labels[machine_target.get()] if display_labels[display.get()] == 'multicolour' else '48k')

    def close():
        nonlocal closed, pending
        closed = True
        pending = None
        cancel_debounce()
        executor.shutdown(wait=False, cancel_futures=True)
        root.destroy()

    root.columnconfigure(0, weight=1)
    root.rowconfigure(1, weight=1)
    header = ttk.Frame(root, padding=(20, 16, 20, 12))
    header.grid(row=0, column=0, sticky='ew')
    header.columnconfigure(0, weight=1)
    ttk.Label(header, text='Spectrum Image Converter', style='Title.TLabel').grid(row=0, column=0, sticky='w')
    ttk.Button(header, text='Open image...', command=open_image).grid(row=0, column=1, rowspan=2, padx=(12,0))
    ttk.Label(header, textvariable=filename).grid(row=1, column=0, sticky='w', pady=(5,0))
    body = ttk.Frame(root, padding=(20,0,20,0))
    body.grid(row=1, column=0, sticky='nsew')
    body.columnconfigure(1, weight=1)
    body.rowconfigure(0, weight=1)
    controls_panel = ttk.Frame(body, style='Card.TFrame')
    controls_panel.grid(row=0, column=0, sticky='ns', padx=(0,14))
    controls_panel.rowconfigure(0, weight=1)
    controls_canvas = tk.Canvas(controls_panel, bg='white', highlightthickness=0, width=300)
    controls_canvas.grid(row=0, column=0, sticky='ns')
    controls_scrollbar = ttk.Scrollbar(controls_panel, orient='vertical', command=controls_canvas.yview)
    controls_scrollbar.grid(row=0, column=1, sticky='ns')
    controls_canvas.configure(yscrollcommand=controls_scrollbar.set)
    sidebar = ttk.Frame(controls_canvas, style='Card.TFrame', padding=16)
    sidebar_window = controls_canvas.create_window(0, 0, window=sidebar, anchor='nw')
    def resize_controls(event=None):
        controls_canvas.itemconfigure(sidebar_window, width=controls_canvas.winfo_width())
        controls_canvas.configure(scrollregion=controls_canvas.bbox('all'))
        if sidebar.winfo_reqheight() > controls_canvas.winfo_height():
            controls_scrollbar.grid()
        else:
            controls_scrollbar.grid_remove()
            controls_canvas.yview_moveto(0)
    sidebar.bind('<Configure>', resize_controls)
    controls_canvas.bind('<Configure>', resize_controls)

    def scroll_controls(event):
        widget = event.widget
        while widget is not None:
            if widget == controls_panel:
                if sidebar.winfo_reqheight() > controls_canvas.winfo_height():
                    controls_canvas.yview_scroll(-int(event.delta/120), 'units')
                return 'break'
            widget = getattr(widget, 'master', None)
    root.bind('<MouseWheel>', scroll_controls)
    sidebar.columnconfigure(0, weight=1)
    ttk.Label(sidebar, text='Conversion', style='Section.TLabel').grid(row=0, column=0, sticky='w')
    conversion_pickers = ttk.Frame(sidebar, style='Card.TFrame')
    conversion_pickers.grid(row=1, column=0, sticky='ew', pady=(9,6))
    conversion_pickers.columnconfigure(0, weight=1)
    mode_picker = ttk.Combobox(conversion_pickers, textvariable=mode, values=tuple(modes), state='readonly', width=26)
    mode_picker.grid(row=3, column=0, sticky='ew')
    ttk.Label(conversion_pickers, text='Conversion style', style='Card.TLabel').grid(row=2, column=0, sticky='w', pady=(10,4))
    preset_frame = ttk.Frame(conversion_pickers, style='Card.TFrame')
    preset_frame.grid(row=4, column=0, sticky='ew', pady=(10,0))
    preset_frame.columnconfigure(0, weight=1)
    ttk.Label(preset_frame, text='Portrait look', style='Card.TLabel').grid(row=0, column=0, sticky='w', pady=(0,4))
    preset_picker = ttk.Combobox(preset_frame, textvariable=portrait_preset, values=tuple(preset_labels), state='readonly', width=26)
    preset_picker.grid(row=1, column=0, sticky='ew')
    ttk.Label(sidebar, textvariable=mode_hint, style='Muted.TLabel', wraplength=240).grid(row=2, column=0, sticky='w')
    ttk.Separator(sidebar).grid(row=3, column=0, sticky='ew', pady=10)
    ttk.Label(sidebar, text='Framing', style='Section.TLabel').grid(row=4, column=0, sticky='w')
    fit_picker = ttk.Combobox(sidebar, textvariable=fit, values=tuple(fits), state='readonly')
    fit_picker.grid(row=5, column=0, sticky='ew', pady=(9,8))
    crop_actions = ttk.Frame(sidebar, style='Card.TFrame')
    crop_actions.grid(row=6, column=0, sticky='ew', pady=(0,8))
    manual_check = ttk.Checkbutton(crop_actions, text='Manual crop', variable=manual)
    manual_check.pack(side='left')
    reset_button = ttk.Button(crop_actions, text='Reset', command=reset_crop)
    reset_button.pack(side='right')
    ttk.Label(sidebar, textvariable=frame_hint, style='Muted.TLabel', wraplength=240).grid(row=8, column=0, sticky='w')
    ttk.Separator(sidebar).grid(row=9, column=0, sticky='ew', pady=10)
    ttk.Label(sidebar, text='Adjustments', style='Section.TLabel').grid(row=10, column=0, sticky='w')
    dither_label = ttk.Label(sidebar, text='Dithering', style='Card.TLabel')
    dither_label.grid(row=11, column=0, sticky='w', pady=(10,4))
    dither_picker = ttk.Combobox(sidebar, textvariable=dither, values=DITHER_MODES, state='readonly')
    dither_picker.grid(row=12, column=0, sticky='ew')
    strength_row = ttk.Frame(sidebar, style='Card.TFrame')
    strength_row.grid(row=13, column=0, sticky='ew', pady=(10,0))
    strength_label = ttk.Label(strength_row, text='Strength', style='Card.TLabel')
    strength_label.pack(side='left')
    ttk.Label(strength_row, textvariable=strength_text, style='Muted.TLabel').pack(side='right')
    strength_slider = ttk.Scale(sidebar, variable=strength, from_=0, to=150)
    strength_slider.grid(row=14, column=0, sticky='ew', pady=(3,6))
    contrast_row = ttk.Frame(sidebar, style='Card.TFrame')
    contrast_row.grid(row=15, column=0, sticky='ew')
    contrast_label = ttk.Label(contrast_row, text='Contrast', style='Card.TLabel')
    contrast_label.pack(side='left')
    ttk.Label(contrast_row, textvariable=contrast_text, style='Muted.TLabel').pack(side='right')
    contrast_slider = ttk.Scale(sidebar, variable=contrast, from_=0.5, to=2)
    contrast_slider.grid(row=16, column=0, sticky='ew', pady=(3,0))

    adjustment_widgets = [widget for widget in sidebar.winfo_children()
                          if widget.grid_info() and int(widget.grid_info()['row']) >= 9]

    images = ttk.Frame(body)
    images.grid(row=0, column=1, sticky='nsew')
    images.columnconfigure((0,1), weight=1, uniform='images')
    images.rowconfigure(1, weight=1)
    output_frame = ttk.Frame(conversion_pickers, style='Card.TFrame')
    output_frame.grid(row=0, column=0, sticky='ew')
    output_frame.columnconfigure(0, weight=1)
    ttk.Label(output_frame, text='Output mode', style='Card.TLabel').grid(row=0, column=0, sticky='w', pady=(0,4))
    display_picker = ttk.Combobox(output_frame, textvariable=display, values=tuple(display_labels), state='readonly', width=26)
    display_picker.grid(row=1, column=0, sticky='ew')
    target_frame = ttk.Frame(output_frame, style='Card.TFrame')
    target_frame.grid(row=2, column=0, sticky='ew', pady=(8,0))
    machine_label = ttk.Label(target_frame, text='Machine', style='Card.TLabel')
    machine_label.grid(row=0, column=0, sticky='w', padx=(0,8))
    machine_picker = ttk.Combobox(target_frame, textvariable=machine_target, values=tuple(machine_labels), state='readonly', width=12)
    machine_picker.grid(row=0, column=1, sticky='w')
    ttk.Label(output_frame, textvariable=display_hint, style='Muted.TLabel', wraplength=240).grid(row=3, column=0, sticky='w', pady=(6,0))
    source_panel = ttk.Frame(images, style='Card.TFrame', padding=12)
    source_panel.grid(row=1, column=0, sticky='nsew', padx=(0,7))
    source_panel.columnconfigure(0, weight=1)
    source_panel.rowconfigure(1, weight=1)
    ttk.Label(source_panel, text='Original photo', style='Section.TLabel').grid(row=0, column=0, sticky='w', pady=(0,10))
    source_canvas = tk.Canvas(source_panel, bg='#172235', highlightthickness=0, width=300, height=350)
    source_canvas.grid(row=1, column=0, sticky='nsew')
    ttk.Label(source_panel, text='Blue outline: automatic crop. Green: manual crop.', style='Muted.TLabel').grid(row=2, column=0, sticky='w', pady=(8,0))
    preview_panel = ttk.Frame(images, style='Card.TFrame', padding=12)
    preview_panel.grid(row=1, column=1, sticky='nsew', padx=(7,0))
    preview_panel.columnconfigure(0, weight=1)
    preview_panel.rowconfigure(1, weight=1)
    preview_header = ttk.Frame(preview_panel, style='Card.TFrame')
    preview_header.grid(row=0, column=0, sticky='ew', pady=(0,10))
    preview_header.columnconfigure(0, weight=1)
    ttk.Label(preview_header, text='Spectrum preview', style='Section.TLabel').grid(row=0, column=0, sticky='w')
    preview_picker = ttk.Combobox(preview_header, textvariable=preview_style, values=('Colour','Monochrome'), state='readonly', width=12)
    preview_picker.grid(row=0, column=1, padx=(8,0))
    preview_canvas = tk.Canvas(preview_panel, bg='#172235', highlightthickness=0, width=300, height=350)
    preview_canvas.grid(row=1, column=0, sticky='nsew')
    ttk.Label(preview_panel, textvariable=preview_status, style='Muted.TLabel').grid(row=2, column=0, sticky='w', pady=(8,0))
    preview_actions = ttk.Frame(images, style='Card.TFrame', padding=(12,10))
    preview_actions.grid(row=2, column=0, columnspan=2, sticky='ew', pady=(12,0))
    ttk.Checkbutton(preview_actions, text='Auto update preview', variable=auto, command=auto_changed).pack(side='left')
    update_button = ttk.Button(preview_actions, text='Update preview', command=manual_update)
    update_button.pack(side='right')

    footer = ttk.Frame(root, padding=(20,14,20,16))
    footer.grid(row=2, column=0, sticky='ew')
    footer.columnconfigure(1, weight=1)
    ttk.Button(footer, text='Export folder...', command=choose_output).grid(row=0, column=0, padx=(0,12))
    ttk.Label(footer, textvariable=destination, wraplength=650).grid(row=0, column=1, sticky='w')
    export_button = ttk.Button(footer, text='Export .SNA + .SCR + PNG', style='Primary.TButton', command=export)
    export_button.grid(row=0, column=2, padx=(12,0))
    ttk.Label(footer, textvariable=status, wraplength=1000).grid(row=1, column=0, columnspan=3, sticky='w', pady=(10,0))
    source_canvas.bind('<Configure>', draw_source)
    source_canvas.bind('<ButtonPress-1>', crop_down)
    source_canvas.bind('<B1-Motion>', crop_move)
    source_canvas.bind('<ButtonRelease-1>', crop_up)
    preview_canvas.bind('<Configure>', draw_preview)
    for variable in (mode, fit, dither, strength, contrast, manual, preview_style, portrait_preset):
        variable.trace_add('write', settings_changed)
    for picker in (display_picker, machine_picker, mode_picker, preset_picker, fit_picker, dither_picker):
        picker.bind('<MouseWheel>', scroll_controls)
    display.trace_add('write', display_changed)
    machine_target.trace_add('write', lambda *args: update_controls())
    root.bind('<Control-o>', lambda event: open_image())
    root.bind('<F5>', lambda event: manual_update())
    root.protocol('WM_DELETE_WINDOW', close)
    update_controls()
    root.after(60, poll)
    root.mainloop()

def main():
    parser = argparse.ArgumentParser(description='Offline image to ZX Spectrum standard or multicolour snapshots and developer packs.')
    parser.add_argument('images', nargs='*', help='Input images; omit to start the GUI.')
    parser.add_argument('-o','--output', help='Output folder (default: alongside each input)')
    parser.add_argument('--mode', choices=('both','color','mono','portrait'), default='both')
    parser.add_argument('--portrait-preset', choices=tuple(PORTRAIT_PRESETS), default='photo',
                        help='Portrait colour look (default: photo)')
    parser.add_argument('--fit', choices=('crop','contain','stretch'), default='crop')
    parser.add_argument('--display', '--display-mode', choices=DISPLAY_MODES, default='standard',
                        help='Standard 8x8 or NIRVANA+ 8x2 multicolour display')
    parser.add_argument('--machine', choices=('48k','128k'), default='48k',
                        help='PAL multicolour target (standard snapshots are always 48k)')
    parser.add_argument('--contrast', type=float, default=1.0)
    parser.add_argument('--no-dither', action='store_true')
    parser.add_argument('--dither', choices=DITHER_MODES, help='Dithering method')
    parser.add_argument('--strength', type=float, default=1.0, help='Dithering strength, 0.0 to 1.5')
    parser.add_argument('--crop-box', nargs=4, type=int, metavar=('LEFT','TOP','RIGHT','BOTTOM'), help='Crop rectangle in source image pixels')
    args = parser.parse_args()
    if not args.images:
        gui()
    else:
        for item in (matched for pattern in args.images for matched in (glob.glob(pattern) or [pattern])):
            try:
                for path in convert(item, args.output, args.mode, args.fit, args.contrast, 'None' if args.no_dither else args.dither, args.strength, args.crop_box, args.portrait_preset, args.display, args.machine):
                    print(path)
            except Exception as exc:
                print(f'ERROR: {item}: {exc}', file=sys.stderr)
                return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
