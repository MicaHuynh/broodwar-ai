"""Cuts the two screenshots of docs/devlog/03-bao-nhieu-probe.md out of one capture of the game window.

    uv run --project tools python tools/label_devblog_screenshot.py <capture.png>

The capture is the 1920x1440 client area of the match "shot-tuned-5h-22". The labels are the median
trips of plot_devblog_mining.py, measured in other matches (E0), not in the one on the picture.
"""

import csv
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

IMG = Path(__file__).resolve().parents[1] / "docs" / "devlog" / "img"
SCALE = 3
SCREEN = (3456, 3632)  # map pixel in the top left corner of the screen
CUT = (1100, 100, 1910, 1000)

capture = Image.open(sys.argv[1]).convert("RGB")
capture.crop((0, 0, 1920, 900)).resize((1280, 600), Image.LANCZOS).save(IMG / "03-game-22-probe.png", optimize=True)

picture = capture.crop(CUT)
draw = ImageDraw.Draw(picture)
font = ImageFont.truetype("segoeuib.ttf", 28)
with open(IMG / "03-chuyen-theo-mo.csv", newline="") as file:
    for field in csv.DictReader(file):
        x = (int(field["px_x"]) - SCREEN[0]) * SCALE - CUT[0]
        y = (int(field["px_y"]) - SCREEN[1]) * SCALE - CUT[1]
        text = f"#{field['dist_rank']}   {float(field['trip_frames']):.0f}"
        half = draw.textlength(text, font=font) / 2 + 9
        draw.rounded_rectangle((x - half, y - 19, x + half, y + 19), 8, fill="white")
        draw.text((x, y), text, font=font, fill="#191919", anchor="mm")
picture.save(IMG / "03-game-mo-danh-so.png", optimize=True)
