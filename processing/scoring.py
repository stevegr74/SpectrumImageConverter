"""Image fidelity comparisons."""
from PIL import ImageOps, ImageFilter, ImageStat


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
