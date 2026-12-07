"""Joint two-frame attribute optimisation with a temporal-difference penalty."""
from functools import lru_cache
from math import isfinite
from PIL import Image, ImageOps
from spectrum.encoding import WIDTH, HEIGHT, PALETTE, spectrum_offset
from processing.colour_matching import dist
from processing.dithering import DIFFUSION, DITHER_MODES, dither_value
from .options import GigascreenOptions


@lru_cache(maxsize=2)
def colour_tables(monochrome=False):
    colours = (0, 7, 15) if monochrome else tuple(i for i in range(16) if i != 8)
    mixes, mapping = [], {}
    for a in colours:
        for b in colours:
            if b < a:
                continue
            mapping[a,b] = mapping[b,a] = len(mixes)
            mixes.append((a, b, tuple((x+y)/2 for x,y in zip(PALETTE[a], PALETTE[b])),
                          dist(PALETTE[a], PALETTE[b])))
    pairs = []
    for bright in (0,1):
        indexes = [0]+list(range(1+8*bright, 8+8*bright))
        for i,a in enumerate(indexes):
            for b in indexes[i:]:
                if monochrome and (a not in colours or b not in colours):
                    continue
                if (a,b) not in pairs:
                    pairs.append((a,b))
    return tuple(mixes), mapping, tuple(pairs)


@lru_cache(maxsize=2048)
def select_frame_pairs(colours, penalty, monochrome=False, warm_tones=False):
    mixes, mapping, pairs = colour_tables(monochrome)
    if (warm_tones and not monochrome and sum(r>=g>=b and r-b>=12 and r-g<=60 and b>=35
                                           for r,g,b in colours) >= len(colours)//4):
        pairs = tuple(pair for pair in pairs if all(a%8 in (0,2,6,7) for a in pair))
    costs = [tuple(dist(rgb, mixed)+penalty*temporal for rgb in colours)
             for _,_,mixed,temporal in mixes]
    endpoint = {a: tuple(dist(rgb, PALETTE[a]) for rgb in colours)
                for a in set(v for pair in pairs for v in pair)}
    single_scores = [sum(min(x,y) for x,y in zip(endpoint[a],endpoint[b])) for a,b in pairs]
    # Complement ordinary nearest-colour candidates with endpoints suggested by
    # the best achievable temporal mixtures (e.g. dark red + yellow skin tones).
    votes = dict.fromkeys(endpoint,0)
    eligible_mixes = [i for i,(a,b,_,_) in enumerate(mixes) if a in votes and b in votes]
    for pixel in range(len(colours)):
        mix = min(eligible_mixes,key=lambda i: costs[i][pixel])
        a,b = mixes[mix][:2]
        votes[a] += 1
        votes[b] += 1
    candidates = sorted(range(len(pairs)), key=lambda i: (single_scores[i],i))[:8]
    voted = sorted(range(len(pairs)), key=lambda i: (-sum(votes[a] for a in set(pairs[i])), single_scores[i],i))[:8]
    candidates = sorted(set(candidates+voted))
    # Equal static errors must not crowd out an endpoint essential to a new
    # temporal colour (205/255 white is the simplest such tie).
    for endpoint_colour in sorted(votes,key=lambda a:(-votes[a],a))[:6]:
        if votes[endpoint_colour]:
            containing = [i for i,pair in enumerate(pairs) if endpoint_colour in pair]
            candidates += sorted(containing,key=lambda i:(single_scores[i],i))[:2]
    candidates = sorted(set(candidates))
    best, best_score = None, float('inf')
    for n,i in enumerate(candidates):
        a,b = pairs[i]
        for j in candidates[n:]:
            c,d = pairs[j]
            errors = [costs[mapping[x,y]] for x,y in ((a,c),(a,d),(b,c),(b,d))]
            score = sum(min(v) for v in zip(*errors))
            if score < best_score:
                best_score, best = score, ((a,b),(c,d))
    return best


def decode_screen(screen):
    from .player import validate_screen
    validate_screen(screen)
    pixels = []
    for y in range(192):
        for x in range(256):
            attr = screen[6144+(y//8)*32+x//8]
            bit = screen[spectrum_offset(x//8,y)] & (128 >> (x%8))
            index = (attr & 7) if bit else ((attr >> 3) & 7)
            pixels.append(PALETTE[index+(8 if attr & 64 else 0)])
    result = Image.new('RGB',(256,192))
    result.putdata(pixels)
    return result


def blend_frames(first, second):
    result = Image.new('RGB',(256,192))
    result.putdata([tuple((a+b+1)//2 for a,b in zip(x,y))
                    for x,y in zip(first.get_flattened_data(),second.get_flattened_data())])
    return result


def convert_gigascreen(image, dither='Floyd-Steinberg', strength=1.0, options=None, monochrome=False, warm_tones=False):
    if image.size != (WIDTH,HEIGHT) or dither not in DITHER_MODES:
        raise ValueError('Expected a 256x192 image and a supported dithering method')
    if not isfinite(strength) or not 0 <= strength <= 1.5:
        raise ValueError('Gigascreen dithering strength must be between 0 and 1.5')
    options = options or image.info.get('_gigascreen_options') or GigascreenOptions()
    image = ImageOps.grayscale(image).convert('RGB') if monochrome else image.convert('RGB')
    pixels = image.load()
    screens = [bytearray(6912), bytearray(6912)]
    palettes = []
    for cy in range(24):
        for cx in range(32):
            colours = tuple(pixels[cx*8+x,cy*8+y] for y in range(8) for x in range(8))
            a,b = select_frame_pairs(colours,options.flicker_penalty,monochrome,warm_tones)
            # Balance temporal phase spatially rather than bias one entire frame.
            if (cx+cy) % 2:
                a,b = b,a
            palettes.append(tuple((x,y,tuple((u+v)/2 for u,v in zip(PALETTE[x],PALETTE[y])),
                                    options.flicker_penalty*dist(PALETTE[x],PALETTE[y]))
                                  for x in a for y in b))
            for screen,pair in zip(screens,(a,b)):
                paper,ink = pair
                screen[6144+cy*32+cx] = (64 if max(pair)>=8 else 0) | ((paper%8)<<3) | (ink%8)
    work = [list(map(float,rgb)) for rgb in image.get_flattened_data()]
    for y in range(HEIGHT):
        direction = -1 if y % 2 else 1
        for x in (range(WIDTH-1,-1,-1) if direction<0 else range(WIDTH)):
            i = y*WIDTH+x
            value = work[i]
            if dither.startswith('Bayer'):
                shift = dither_value(x,y,dither)*64*strength
                value = [v+shift for v in value]
            choices = palettes[(y//8)*32+x//8]
            choice = min(range(4),key=lambda k: dist(value,choices[k][2])+choices[k][3])
            first,second,blended,_ = choices[choice]
            for screen,bit in zip(screens,(choice//2,choice%2)):
                if bit:
                    screen[spectrum_offset(x//8,y)] |= 128 >> (x%8)
            if dither in DIFFUSION:
                for dx,dy,weight in DIFFUSION[dither]:
                    nx,ny = x+dx*direction,y+dy
                    if 0<=nx<WIDTH and ny<HEIGHT:
                        for k in range(3):
                            work[ny*WIDTH+nx][k] += max(-255,min(255,work[i][k]-blended[k]))*weight*strength
    frames = tuple(decode_screen(bytes(s)) for s in screens)
    preview = blend_frames(*frames)
    diffs = [abs(.299*(a[0]-b[0])+.587*(a[1]-b[1])+.114*(a[2]-b[2]))
             for a,b in zip(frames[0].get_flattened_data(),frames[1].get_flattened_data())]
    preview.info['_gigascreen_frames'] = frames
    preview.info['gigascreen_stats'] = {'mean_luma_delta':sum(diffs)/len(diffs),
        'max_luma_delta':max(diffs), 'flicker_penalty':options.flicker_penalty}
    preview.info['gigascreen_dither'] = dither
    return bytes(screens[0]+screens[1]), preview
