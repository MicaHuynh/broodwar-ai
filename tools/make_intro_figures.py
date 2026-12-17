"""Figures for the opening post of the mining series (docs/devlog/04-brood-war-la-gi.md).

    uv run --project tools python tools/make_intro_figures.py <captures> "<StarCraft>/Maps/.../(4)Circuit Breaker.scx"

<captures> holds protoss.png, terran.png and zerg.png: the 1920x1440 game window at the start of a melee
match on Circuit Breaker. The labels are in Vietnamese because the figures go into the post.
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent / "lab_map"))
from make_lab_map import clock_of, read_sections, read_units, start_positions
from mpq import read_file

OUT = Path(__file__).resolve().parents[1] / "docs" / "devlog" / "img"
MINERALS, GEYSER = (176, 177, 178), 188
BACK, PANEL, INK, MUTED = "#14171c", "#1d2229", "#e3e6ea", "#a3abb6"
BLUE, GREEN, YELLOW = "#4aa3ff", "#57c785", "#ffd166"


def tag(draw, text, at, target=None, size=34):
    font = ImageFont.truetype("segoeuib.ttf", size)
    half = draw.textlength(text, font=font) / 2 + 16
    if target:
        draw.line((*at, *target), fill=YELLOW, width=5)
        draw.ellipse((target[0] - 9, target[1] - 9, target[0] + 9, target[1] + 9), fill=YELLOW)
    draw.rounded_rectangle((at[0] - half, at[1] - 28, at[0] + half, at[1] + 28), 10, fill=BACK, outline=YELLOW, width=3)
    draw.text(at, text, font=font, fill=INK, anchor="mm")


def opening(captures):
    picture = Image.open(captures / "protoss.png").convert("RGB").crop((0, 0, 1920, 930))
    draw = ImageDraw.Draw(picture)
    tag(draw, "Nexus (nhà chính)", (420, 520), (880, 600))
    tag(draw, "4 probe (công nhân)", (470, 800), (930, 780))
    tag(draw, "Mỏ khoáng", (1320, 400), (1520, 470))
    tag(draw, "Mỏ gas", (520, 110), (790, 110))
    tag(draw, "Khoáng, gas, dân số", (1310, 150), (1340, 50))
    picture.resize((1280, 620), Image.LANCZOS).save(OUT / "04-dau-tran.png", optimize=True)


def three_races(captures):
    # One cut per race, with the main building in the middle.
    centres = {"protoss": (1056, 640), "terran": (1048, 650), "zerg": (900, 660)}
    names = {"protoss": "Protoss: Nexus, probe", "terran": "Terran: Command Center, SCV", "zerg": "Zerg: Hatchery, drone"}
    sheet = Image.new("RGB", (3 * 560 + 40, 620), BACK)
    draw = ImageDraw.Draw(sheet)
    for i, (race, (x, y)) in enumerate(centres.items()):
        cut = Image.open(captures / f"{race}.png").convert("RGB").crop((x - 280, y - 270, x + 280, y + 270))
        sheet.paste(cut, (i * 580, 0))
        draw.text((i * 580 + 280, 580), names[race], font=ImageFont.truetype("segoeuib.ttf", 32), fill=INK, anchor="mm")
    sheet.resize((1290, 465), Image.LANCZOS).save(OUT / "04-ba-toc.png", optimize=True)


def overview(source):
    bodies = dict(read_sections(read_file(Path(source).read_bytes(), "staredit\\scenario.chk")))
    width, height = (int.from_bytes(bodies[b"DIM "][i:i + 2], "little") * 32 for i in (0, 2))
    units = read_units(bodies[b"UNIT"])
    plt.rcParams.update({"font.family": "Segoe UI", "font.size": 11})
    figure, axes = plt.subplots(figsize=(6.4, 6.4), facecolor=BACK)
    axes.set_facecolor(PANEL)
    fields = [(u[1], u[2]) for u in units if u[3] in MINERALS]
    geysers = [(u[1], u[2]) for u in units if u[3] == GEYSER]
    axes.scatter(*zip(*fields), s=16, marker="s", color=BLUE, label="Mỏ khoáng")
    axes.scatter(*zip(*geysers), s=34, marker="^", color=GREEN, label="Mỏ gas")
    for home in start_positions(units):
        near = sum(abs(x - home[0]) < 400 and abs(y - home[1]) < 400 for x, y in fields)
        clock = clock_of(home, (width, height))
        print(clock, home, "mineral fields:", near)
        axes.scatter(*home, s=330, marker="o", color=YELLOW, zorder=3, label=None)
        axes.text(*home, clock, ha="center", va="center", color=BACK, fontsize=10, fontweight="bold", zorder=4)
    print("size", width // 32, height // 32, "fields", len(fields), "geysers", len(geysers))
    axes.set(xlim=(0, width), ylim=(height, 0), aspect="equal", xticks=[], yticks=[])
    for spine in axes.spines.values():
        spine.set_color("#2f3743")
    axes.legend(loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=2, frameon=False, labelcolor=MUTED)
    figure.savefig(OUT / "04-ban-do.png", dpi=160, bbox_inches="tight", facecolor=BACK)


if __name__ == "__main__":
    opening(Path(sys.argv[1]))
    three_races(Path(sys.argv[1]))
    overview(sys.argv[2])
