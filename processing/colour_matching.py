"""Established deterministic RGB pair selection."""
from functools import lru_cache
from spectrum.encoding import PALETTE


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
