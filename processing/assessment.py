"""Content-region colour, structure and edge assessment shared with local tools."""
from PIL import ImageOps, ImageFilter, ImageChops, ImageStat
from .perceptual import rgb_to_lab, delta_e_2000
from .scoring import portrait_accuracy_score


def metrics(source, preview, top=0, region=None):
    # Compare at equal framing. Blur only the colour/tone assessment to integrate
    # the dither; measure local structural similarity and edges separately.
    box = region or (0, top, 256, 192)
    a = source.crop(box).filter(ImageFilter.GaussianBlur(1.1))
    b = preview.crop(box).filter(ImageFilter.GaussianBlur(1.1))
    small_a, small_b = a.resize((64,46)), b.resize((64,46))
    colour = sum(delta_e_2000(rgb_to_lab(x),rgb_to_lab(y)) for x,y in
                 zip(small_a.get_flattened_data(),small_b.get_flattened_data()))/(64*46)
    ga, gb = ImageOps.grayscale(a), ImageOps.grayscale(b)
    similarities = []
    for y in range(0,ga.height-7,8):
        for x in range(0,ga.width-7,8):
            aa = list(ga.crop((x,y,x+8,y+8)).get_flattened_data())
            bb = list(gb.crop((x,y,x+8,y+8)).get_flattened_data())
            ma, mb = sum(aa)/64, sum(bb)/64
            va, vb = sum((v-ma)**2 for v in aa)/64, sum((v-mb)**2 for v in bb)/64
            cov = sum((v-ma)*(w-mb) for v,w in zip(aa,bb))/64
            similarities.append(((2*ma*mb+6.5025)*(2*cov+58.5225))/
                                ((ma*ma+mb*mb+6.5025)*(va+vb+58.5225)))
    if not similarities:
        # Tiny/narrow content still has a valid structural comparison; do not
        # include letterboxing merely to manufacture an 8x8 region.
        aa,bb=list(ga.get_flattened_data()),list(gb.get_flattened_data())
        count=len(aa)
        ma,mb=sum(aa)/count,sum(bb)/count
        va,vb=sum((v-ma)**2 for v in aa)/count,sum((v-mb)**2 for v in bb)/count
        cov=sum((v-ma)*(w-mb) for v,w in zip(aa,bb))/count
        similarities.append(((2*ma*mb+6.5025)*(2*cov+58.5225))/
                            ((ma*ma+mb*mb+6.5025)*(va+vb+58.5225)))
    edge = ImageStat.Stat(ImageChops.difference(ga.filter(ImageFilter.FIND_EDGES),
                                                gb.filter(ImageFilter.FIND_EDGES))).mean[0]
    return {'delta_e_2000':colour, 'local_ssim':sum(similarities)/len(similarities),
            'edge_mae':edge, 'legacy_score':portrait_accuracy_score(source,preview)}
