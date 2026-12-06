"""Generate the original synthetic public examples; no private images are used."""
from pathlib import Path
import sys
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import spectrum_converter as converter


def source_image():
    image = Image.new('RGB', (256, 184))
    pixels = image.load()
    for y in range(184):
        for x in range(256):
            row, column = y//2, x//8
            bright = (row+column) % 2
            ink = (row+column) % 8
            paper = (row//3+column*3+1) % 8
            colour = ink if (x+y) % 2 else paper
            pixels[x, y] = converter.PALETTE[colour+8*bright]
    return image


def main():
    output = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='multicolour-sample-') as directory:
        source = Path(directory)/'colour_test.png'
        source_image().save(source)
        for target in ('48k', '128k'):
            paths = converter.convert(source, output, 'color', 'stretch', dither='None',
                                      display_mode='multicolour', machine=target)
            for path in paths:
                print(path)


if __name__ == '__main__':
    main()
