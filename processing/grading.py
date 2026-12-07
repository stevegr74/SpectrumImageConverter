"""Portrait filters, independent of encoding and presentation."""
import json
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageOps, ImageEnhance, ImageFilter, ImageStat
from spectrum.encoding import WIDTH, HEIGHT


@lru_cache(maxsize=1)
def reference_colour_filter():
    path = Path(__file__).resolve().parents[1]/'portrait_colour_profile.json'
    try:
        with path.open(encoding='utf-8') as handle:
            profile = json.load(handle)
    except FileNotFoundError as exc:
        raise FileNotFoundError('Reference presets need portrait_colour_profile.json beside spectrum_converter.py') from exc
    return ImageFilter.Color3DLUT(profile['size'], profile['table'])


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
