"""Original generated fixture; no photographs or external assets."""
from PIL import Image, ImageDraw

def synthetic_image():
    image = Image.new('RGB', (96, 144), (130, 145, 160))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 30, 143), fill=(45, 75, 100))
    draw.rectangle((65, 0, 95, 143), fill=(220, 205, 170))
    draw.ellipse((20, 15, 80, 110), fill=(175, 140, 110))
    draw.ellipse((18, 6, 80, 50), fill=(45, 35, 28))
    draw.ellipse((34, 52, 40, 58), fill=(20, 25, 30))
    draw.ellipse((60, 52, 66, 58), fill=(20, 25, 30))
    draw.line((43, 85, 60, 84), fill=(100, 65, 50), width=2)
    draw.rectangle((18, 111, 81, 143), fill=(200, 205, 210))
    return image
