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
    """Launch the Tkinter presentation layer."""
    from presentation.gui import gui as run_gui
    return run_gui()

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
