"""Draw the FireTwins icon (a flame) and write pyfds.ico: ``python packaging/installer/make_icon.py``."""
from pathlib import Path

from PIL import Image, ImageDraw

S = 1024


def flame(draw, box, fill):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    pts = [(0.50, 0.00), (0.66, 0.22), (0.86, 0.45), (0.95, 0.68), (0.82, 0.90), (0.50, 1.00),
           (0.18, 0.90), (0.05, 0.68), (0.16, 0.48), (0.30, 0.58), (0.36, 0.32), (0.50, 0.00)]
    draw.polygon([(x0 + px * w, y0 + py * h) for px, py in pts], fill=fill)


img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((0, 0, S - 1, S - 1), radius=S // 5, fill=(30, 36, 48, 255))
flame(d, (S * .20, S * .10, S * .80, S * .90), (230, 70, 30, 255))
flame(d, (S * .31, S * .35, S * .69, S * .88), (255, 170, 40, 255))
flame(d, (S * .41, S * .58, S * .59, S * .86), (255, 235, 150, 255))
out = Path(__file__).with_name("pyfds.ico")
img.save(out, sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)])
print("wrote", out)
