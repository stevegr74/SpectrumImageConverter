"""Original synthetic Gigascreen demonstration; no photographs or ROMs."""
from pathlib import Path
import sys
import tempfile
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from PIL import Image, ImageDraw
from application.service import convert
from gigascreen.options import GigascreenOptions


def picture():
    image = Image.new('RGB',(256,192))
    draw = ImageDraw.Draw(image)
    colours = [(230,230,230),(103,103,103),(103,0,0),(128,103,0),
               (103,128,128),(0,103,128),(128,0,103),(205,230,0)]
    for row in range(12):
        for col in range(8):
            rgb = colours[(row//2+col)%len(colours)]
            draw.rectangle((col*32,row*16,col*32+31,row*16+15),fill=rgb)
    draw.rectangle((32,40,223,151),fill=(0,0,0))
    draw.ellipse((48,48,127,135),fill=(180,140,100))
    draw.ellipse((67,72,75,80),fill=(0,0,0))
    draw.ellipse((100,72,108,80),fill=(0,0,0))
    draw.line((75,110,101,110),fill=(80,45,35),width=2)
    draw.rectangle((144,56,207,135),fill=(230,230,230))
    for y in range(64,129,16):
        draw.line((152,y,199,y),fill=(103,128,128),width=4)
    return image


def main():
    destination = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='gigascreen-synthetic-') as directory:
        source = Path(directory)/'colour_card.png'
        picture().save(source)
        convert(source,destination,mode='color',fit='stretch',dither='Floyd-Steinberg',
                display_mode='gigascreen',gigascreen_options=GigascreenOptions(.06))
    print('Generated synthetic 128K PAL snapshot and developer pack.')


if __name__=='__main__':main()
