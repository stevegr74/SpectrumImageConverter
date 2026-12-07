"""Attribute-constrained colour quantisation and rendering."""
from PIL import Image
from spectrum.encoding import WIDTH, HEIGHT, PALETTE, spectrum_offset
from processing.colour_matching import dist, select_colour_pair
from processing.dithering import dither_value, DIFFUSION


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
