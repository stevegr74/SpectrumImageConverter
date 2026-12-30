"""Optional photographic preprocessing and immutable settings."""
from dataclasses import dataclass
from math import isfinite
from PIL import Image, ImageFilter, ImageOps


@dataclass(frozen=True)
class PhotoOptions:
    metric: str = 'lab'
    edge_aware: bool = True
    denoise: bool = True
    detail: float = .6
    neighbourhood: bool = True
    linear_light: bool = False
    focus_box: tuple | None = None
    palette_algorithm: str = 'existing'

    def __post_init__(self):
        if self.palette_algorithm not in ('existing', 'subcell'):
            raise ValueError('Photo palette algorithm must be existing or subcell')
        if self.metric not in ('lab', 'rgb'):
            raise ValueError('Photo metric must be lab or rgb')
        if not isfinite(self.detail) or not 0 <= self.detail <= 2:
            raise ValueError('Photo detail must be between 0 and 2')
        if self.focus_box is not None:
            if (len(self.focus_box) != 4 or not all(isfinite(v) for v in self.focus_box)
                or not 0 <= self.focus_box[0] < self.focus_box[2] <= 256
                or not 0 <= self.focus_box[1] < self.focus_box[3] <= 192):
                raise ValueError('Focus box must lie inside the 256 x 192 output')
            object.__setattr__(self, 'focus_box', tuple(self.focus_box))

    def focused(self, x, y):
        box = self.focus_box
        return box is not None and box[0] <= x < box[2] and box[1] <= y < box[3]


def prepare_photo(image, options, mask=None):
    """Reduce small flat-area noise and enhance bounded luminance detail."""
    source = list(image.get_flattened_data())
    grey = ImageOps.grayscale(image)
    luma = list(grey.get_flattened_data())
    smooth = list(grey.filter(ImageFilter.GaussianBlur(.7)).get_flattened_data())
    median = list(image.filter(ImageFilter.MedianFilter(3)).get_flattened_data()) if options.denoise else source
    output = []
    width = image.width
    for i, (rgb, clean, light, soft) in enumerate(zip(source, median, luma, smooth)):
        high = light-soft
        focused = options.focused(i % width, i//width)
        strength = options.detail*(1.5 if focused else 1)
        detail = max(-12, min(12, high*strength)) if abs(high) >= 2 else 0
        # Median filtering acts only on small deviations in smooth areas.
        use_clean = options.denoise and abs(high) < 8 and max(abs(a-b) for a, b in zip(rgb, clean)) < 24
        output.append(tuple(max(0, min(255, round((a+b)/2+detail if use_clean else a+detail)))
                            for a, b in zip(rgb, clean)))
    prepared = Image.new('RGB', image.size)
    prepared.putdata(output)
    if mask is not None:
        prepared = Image.composite(prepared, Image.new('RGB', image.size), mask)
    prepared.info['_photo_options'] = options
    return prepared
