"""Monochrome conversion."""
from PIL import Image, ImageOps
from spectrum.encoding import WIDTH, HEIGHT, spectrum_offset, display_size
from processing.dithering import dither_value, DIFFUSION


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
    if display_mode == 'gigascreen':
        from gigascreen.conversion import convert_gigascreen
        return convert_gigascreen(im, dither, strength, monochrome=True)
    screen, preview = convert_mono(im, dither, strength)
    if display_mode == 'multicolour':
        return screen[:6144] + bytes([0x47])*2944, preview
    return screen, preview
