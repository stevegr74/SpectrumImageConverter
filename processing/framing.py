"""Loading and framing."""
from PIL import Image, ImageOps, ImageEnhance
from spectrum.encoding import WIDTH, HEIGHT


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
