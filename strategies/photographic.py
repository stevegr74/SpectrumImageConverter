"""Experimental perceptual photo strategy, respecting native attribute geometry."""
from functools import lru_cache
from math import exp
from PIL import Image, ImageOps
from processing.perceptual import (rgb_to_lab, lab_squared, delta_e_2000,
                                   linear_channel, srgb_channel)
from processing.photo import PhotoOptions
from spectrum.encoding import WIDTH, HEIGHT, PALETTE, spectrum_offset, display_size
from processing.dithering import DIFFUSION


@lru_cache(maxsize=2)
def palette_pairs(linear_light):
    result = []
    for bright in (0, 1):
        indexes = [0]+list(range(1+8*bright, 8+8*bright))
        for i, a in enumerate(indexes):
            for b in indexes[i:]:
                first, second = PALETTE[a], PALETTE[b]
                mixtures = []
                for step in range(9):
                    f = step/8
                    if linear_light:
                        mixed = tuple(round(255*srgb_channel((1-f)*linear_channel(x/255)+f*linear_channel(y/255)))
                                      for x, y in zip(first, second))
                    else:
                        mixed = tuple(round((1-f)*x+f*y) for x, y in zip(first, second))
                    mixtures.append((mixed, rgb_to_lab(mixed)))
                result.append((a, b, rgb_to_lab(first), rgb_to_lab(second), tuple(mixtures)))
    return tuple(result)


@lru_cache(maxsize=4096)
def candidates(colours, metric, linear_light, focused):
    """Lab shortlist, then Delta E 2000 evaluation of the strongest candidates."""
    mean = tuple(round(sum(c[k] for c in colours)/len(colours)) for k in range(3))
    target = rgb_to_lab(mean)
    sample = colours[::max(1, len(colours)//8)]
    sample_lab = [rgb_to_lab(rgb) for rgb in sample]
    lights = [lab[0] for lab in sample_lab]
    low, high = min(lights), max(lights)
    ranked = []
    for index, (a, b, la, lb, mixtures) in enumerate(palette_pairs(linear_light)):
        if metric == 'lab':
            point = min(range(9), key=lambda j: lab_squared(target, mixtures[j][1]))
            average_error = lab_squared(target, mixtures[point][1])
            endpoint_error = sum(min(lab_squared(lab, la), lab_squared(lab, lb)) for lab in sample_lab)/len(sample_lab)
        else:
            distance = lambda x, y: sum(k*(v-w)**2 for k, v, w in zip((3,5,2), x, y))/25
            point = min(range(9), key=lambda j: distance(mean, mixtures[j][0]))
            average_error = distance(mean, mixtures[point][0])
            endpoint_error = sum(min(distance(rgb, PALETTE[a]), distance(rgb, PALETTE[b])) for rgb in sample)/len(sample)
        # Local extrema preserve outlines, eyes and highlights. Focus is explicit.
        span = max(0, min(la[0], lb[0])-low)**2 + max(0, high-max(la[0], lb[0]))**2
        detail = (.35 if focused else .1)*span + .015*endpoint_error
        ranked.append((average_error+detail, index, point, detail))
    ranked.sort()
    shortlist = []
    for approximate, index, point, detail in ranked[:6]:
        mixture = palette_pairs(linear_light)[index][4][point][1]
        error = delta_e_2000(target, mixture)**2 if metric == 'lab' else approximate-detail
        shortlist.append((error+detail, index))
    return tuple(sorted(shortlist)), target


@lru_cache(maxsize=4096)
def subcell_candidates(colours, metric, linear_light, focused):
    """Rerank the established shortlist against 2x2 sub-patch means.

    This preserves the locally tested raster experiment and extends the same
    rule to the sixteen sub-patches in a standard 8x8 attribute cell.
    """
    pool, mean = candidates(colours, metric, linear_light, focused)
    patches = []
    for y in range(0, len(colours)//8, 2):
        for x in range(0, 8, 2):
            group = (y*8+x, y*8+x+1, (y+1)*8+x, (y+1)*8+x+1)
            rgb = tuple(round(sum(colours[i][k] for i in group)/4) for k in range(3))
            patches.append((rgb, rgb_to_lab(rgb)))
    ranked = []
    for _, index in pool:
        mixtures = palette_pairs(linear_light)[index][4]
        if metric == 'lab':
            error = sum(min(delta_e_2000(lab, mixed_lab)**2 for _, mixed_lab in mixtures)
                        for _, lab in patches)/len(patches)
        else:
            error = sum(min(sum(k*(a-b)**2 for k,a,b in zip((3,5,2),rgb,mixed))/25
                            for mixed,_ in mixtures) for rgb,_ in patches)/len(patches)
        ranked.append((error, index))
    return tuple(sorted(ranked)), mean


def render_photographic(image, display_mode='standard', options=None):
    display_size(display_mode)
    if display_mode == 'gigascreen':
        raise ValueError('Perceptual photo currently supports Standard and Raster Multicolour only')
    options = options or image.info.get('_photo_options') or PhotoOptions()
    cell_height, top = (2, 8) if display_mode == 'multicolour' else (8, 0)
    rows = (HEIGHT-top)//cell_height
    pixels = image.load()
    pools, means, selected = [], [], []
    pairs = palette_pairs(options.linear_light)
    choose_candidates = subcell_candidates if options.palette_algorithm == 'subcell' else candidates
    for row in range(rows):
        for col in range(32):
            colours = tuple(pixels[col*8+x, top+row*cell_height+y]
                            for y in range(cell_height) for x in range(8))
            pool, mean = choose_candidates(colours, options.metric, options.linear_light,
                                    options.focused(col*8+4, top+row*cell_height+cell_height/2))
            pools.append(pool); means.append(mean); selected.append(pool[0][1])
    if options.neighbourhood:
        # One deterministic forward/backward coordinate sweep. High-contrast
        # boundaries reduce this palette-continuity penalty rather than blur edges.
        for order in (range(len(selected)), range(len(selected)-1, -1, -1)):
            for i in order:
                row, col = divmod(i, 32)
                neighbours = [j for j in (i-1 if col else -1, i+1 if col<31 else -1,
                                          i-32 if row else -1, i+32 if row+1<rows else -1) if j >= 0]
                def cost(candidate):
                    local, pair_index = candidate
                    a, b = pairs[pair_index][2:4]
                    penalty = 0
                    for j in neighbours:
                        edge = lab_squared(means[i], means[j])
                        gate = exp(-edge/180)
                        na, nb = pairs[selected[j]][2:4]
                        distance = min(lab_squared(a, na)+lab_squared(b, nb),
                                       lab_squared(a, nb)+lab_squared(b, na))
                        penalty += gate*distance/1500
                    return local+penalty, pair_index
                selected[i] = min(pools[i], key=cost)[1]
    attrs = bytearray(len(selected))
    for i, index in enumerate(selected):
        a, b = pairs[index][:2]
        attrs[i] = (64 if a>=8 or b>=8 else 0) | ((a%8)<<3) | (b%8)
    bitmap = bytearray(6144)
    preview = Image.new('RGB', (WIDTH, HEIGHT))
    rendered = preview.load()
    source = list(image.get_flattened_data())
    grey = list(ImageOps.grayscale(image).get_flattened_data())
    work = [list(map(float, rgb)) for rgb in source]
    if options.linear_light:
        work = [[linear_channel(v/255)*255 for v in rgb] for rgb in source]
    palette_work = [[linear_channel(v/255)*255 for v in rgb] if options.linear_light else rgb for rgb in PALETTE]
    for y in range(top, HEIGHT):
        direction = -1 if y % 2 else 1
        for x in (range(WIDTH-1, -1, -1) if direction<0 else range(WIDTH)):
            i = y*WIDTH+x
            a, b, la, lb = pairs[selected[(y-top)//cell_height*32+x//8]][:4]
            value = work[i]
            # Lab chooses the attribute pair; RGB error diffusion controls its
            # coverage. Using Lab's nonlinear midpoint here biases blend density.
            bit = sum(k*(v-w)**2 for k,v,w in zip((3,5,2), value, palette_work[b])) < sum(k*(v-w)**2 for k,v,w in zip((3,5,2), value, palette_work[a]))
            colour = b if bit else a
            rendered[x, y] = PALETTE[colour]
            if bit:
                bitmap[spectrum_offset(x//8, y)] |= 128 >> (x % 8)
            neighbours = []
            for dx, dy, weight in DIFFUSION['Floyd-Steinberg']:
                nx, ny = x+dx*direction, y+dy
                if 0 <= nx < WIDTH and ny < HEIGHT:
                    gate = exp(-abs(grey[i]-grey[ny*WIDTH+nx])/18) if options.edge_aware else 1
                    if gate >= .15:
                        neighbours.append((ny*WIDTH+nx, weight, gate))
            total = sum(weight*gate for _, weight, gate in neighbours)
            available = sum(weight for _, weight, _ in neighbours)
            if total:
                error = [max(-128, min(128, value[k]-palette_work[colour][k])) for k in range(3)]
                for j, weight, gate in neighbours:
                    fraction = weight*gate*available/total
                    for k in range(3):
                        work[j][k] += error[k]*fraction
    preview.info['multicolour_dither'] = 'Edge-aware Floyd-Steinberg' if options.edge_aware else 'Floyd-Steinberg'
    return bytes(bitmap+attrs), preview
