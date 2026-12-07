"""Dither kernels and ordered threshold matrices."""

DITHER_MODES = ('None', 'Bayer 2x2', 'Bayer 4x4', 'Bayer 8x8',
                'Floyd-Steinberg', 'Atkinson', 'Sierra Lite')

DIFFUSION = {
    'Floyd-Steinberg': ((1,0,7/16),(-1,1,3/16),(0,1,5/16),(1,1,1/16)),
    'Atkinson': ((1,0,1/8),(2,0,1/8),(-1,1,1/8),(0,1,1/8),(1,1,1/8),(0,2,1/8)),
    'Sierra Lite': ((1,0,2/4),(-1,1,1/4),(0,1,1/4)),
}

def bayer_matrix(size):
    matrix = [[0]]
    while len(matrix) < size:
        n = len(matrix)
        matrix = [[4*matrix[y%n][x%n] + ((0,2)[x//n] if y<n else (3,1)[x//n])
                   for x in range(2*n)] for y in range(2*n)]
    return matrix


def dither_value(x, y, mode):
    if mode.startswith('Bayer'):
        size = int(mode.split()[1].split('x')[0])
        return (BAYERS[size][y%size][x%size]+0.5)/(size*size) - .5
    return 0.0

BAYERS = {size: bayer_matrix(size) for size in (2,4,8)}
