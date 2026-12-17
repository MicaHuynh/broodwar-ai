"""Figures for the second post of the mining series (docs/devlog/05-mot-chuyen-dao.md).

    uv run --project tools python tools/plot_devblog_trip.py

Reads the per-frame matches of E0 (bot 4cf9f4e, one probe per field) from data/raw/. Writes the PNG
files and the plotted numbers (CSV) to docs/devlog/img/. The labels are in Vietnamese because the
figures go into the post.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analyze_e0 import RAW, REPO, load
from analyze_e0_track import split_all

COMMIT = "4cf9f4e"
OUT = REPO / "docs" / "devlog" / "img"
BACK, INK, MUTED, GRID = "#14171c", "#e3e6ea", "#a3abb6", "#2f3743"
ORANGE, BLUE, GREY, TEAL, VIOLET = "#d95926", "#3987e5", "#59616d", "#199e70", "#9085e9"
PARTS = {
    "Rời Nexus": (["depot_start"], ORANGE),
    "Đi tới mỏ": (["travel_out", "patch_settle"], BLUE),
    "Đào": (["mine_count", "mine_tail"], GREY),
    "Về Nexus": (["patch_start", "travel_back"], TEAL),
    "Chờ giao khoáng": (["depot_settle"], VIOLET),
}

plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 11, "text.color": INK, "axes.edgecolor": GRID,
    "figure.facecolor": BACK, "axes.facecolor": BACK, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "xtick.major.size": 0, "ytick.major.size": 0,
})


def save(figure, name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    data.to_csv(OUT / f"{name}.csv", index=False)
    figure.savefig(OUT / f"{name}.png", dpi=160, bbox_inches="tight", facecolor=BACK)
    plt.close(figure)


def title(axes, text, note):
    axes.set_title(text, loc="left", fontsize=14, fontweight="semibold", pad=26)
    axes.text(0, 1.02, note, transform=axes.transAxes, color=MUTED, fontsize=10, va="bottom")


def parts_by_field(split):
    """Where the frames of a trip go, at the nine fields of the 5h base."""
    table = pd.DataFrame({name: split[columns].sum(axis=1) for name, (columns, _) in PARTS.items()})
    table["dist_rank"], table["trip_frames"] = split["dist_rank"], split["trip_frames"]
    means = table.groupby("dist_rank").mean().round(1)
    means["trips"] = table.groupby("dist_rank").size()

    figure, axes = plt.subplots(figsize=(8, 4.8))
    left = np.zeros(len(means))
    for name, (_, color) in PARTS.items():
        axes.barh(means.index, means[name], left=left, height=0.66, color=color, label=name,
                  edgecolor=BACK, linewidth=1.5)
        for y, x, value in zip(means.index, left, means[name]):
            if value >= 10:
                axes.text(x + value / 2, y, f"{value:.0f}", ha="center", va="center", fontsize=9.5, color="white")
        left += means[name].to_numpy()
    for y, total in zip(means.index, means["trip_frames"]):
        axes.text(total + 2, y, f"{total:.0f}", va="center", color=INK, fontweight="semibold")
    axes.set_yticks(means.index, [f"#{rank}" for rank in means.index])
    axes.invert_yaxis()
    axes.set(xlim=(0, 190), xlabel="Frame")
    axes.legend(ncol=5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.14), fontsize=9.5,
                handlelength=1, columnspacing=1.2)
    title(axes, "Các đoạn của một chuyến đào ở 9 mỏ base 5h", "Trung bình mỗi chuyến. Mỏ xếp theo thứ hạng gần Nexus.")
    save(figure, "05-cac-doan", means.reset_index())


def departures(trips, split):
    """Distance covered after the delivery, fields #1 and #2, first 40 frames (median over trips)."""
    ranks = split.set_index(["run_id", "patch_tile_x", "patch_tile_y"])["dist_rank"].to_dict()
    rows = []
    for run_id, group in trips.groupby("run_id"):
        track = pd.read_csv(RAW / run_id / "track.csv").set_index(["worker_id", "frame"])
        for trip in group.itertuples():
            rank = ranks[(run_id, trip.patch_tile_x, trip.patch_tile_y)]
            if rank not in (1, 2):
                continue
            part = track.loc[trip.worker_id].loc[trip.start_frame : trip.start_frame + 40]
            moved = np.hypot(part["x"] - part["x"].iloc[0], part["y"] - part["y"].iloc[0]).to_numpy()
            rows += [{"dist_rank": rank, "frame": i, "pixels": value} for i, value in enumerate(moved)]
    table = pd.DataFrame(rows).groupby(["dist_rank", "frame"])["pixels"].median().unstack(0)

    figure, axes = plt.subplots(figsize=(7.4, 4))
    for rank, color, frame in ((2, BLUE, 18), (1, ORANGE, 33)):
        axes.plot(table.index, table[rank], color=color, linewidth=2)
        axes.text(frame - 1, table[rank][frame] + 3, f"Mỏ #{rank}", ha="right", color=INK, fontweight="semibold")
    axes.grid(axis="y", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    axes.set(xlim=(0, 40), ylim=(0, None), xlabel="Frame sau khi giao khoáng", ylabel="Pixel đã rời khỏi chỗ giao")
    title(axes, "Probe của mỏ #1 rời Nexus chậm hơn khoảng 16 frame", "Base 5h, trung vị qua các chuyến. Hai mỏ cùng cách Nexus 103 pixel.")
    save(figure, "05-roi-nexus", table.reset_index())


def trip_steps(split):
    """How often every trip time occurs, over all 36 fields."""
    counts = split["trip_frames"].value_counts().sort_index()
    shown = counts[(counts.index >= 138) & (counts.index <= 205)]
    figure, axes = plt.subplots(figsize=(8, 3.8))
    on_step = shown.index % 9 == 6
    axes.bar(shown.index[on_step], shown[on_step], width=0.8, color=BLUE)
    axes.bar(shown.index[~on_step], shown[~on_step], width=0.8, color=GREY)
    for frames in (150, 159, 168, 177):
        axes.text(frames, shown[frames] + 18, str(frames), ha="center", color=INK, fontweight="semibold")
    axes.grid(axis="y", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    axes.set(xlabel="Thời gian một chuyến (frame)", ylabel="Số chuyến")
    title(axes, "Thời gian chuyến tập trung ở các mốc cách nhau 9 frame",
          f"{len(split):,} chuyến ở 36 mỏ, 4 vị trí. Màu xanh: 141, 150, 159, 168, 177...".replace(",", ".", 1))
    save(figure, "05-bac-9-frame", counts.rename("trips").reset_index())


def main():
    runs, trips = load(COMMIT)
    trips = trips[trips["variant"] == "one-per-patch-lab"]
    split = split_all(runs, trips)
    ranks = pd.concat([pd.read_csv(RAW / run / "patches.csv")[["tile_x", "tile_y", "dist_rank"]].assign(run_id=run)
                       for run in split["run_id"].unique()])
    split = split.merge(ranks, left_on=["run_id", "patch_tile_x", "patch_tile_y"], right_on=["run_id", "tile_x", "tile_y"])
    print(split["run_id"].nunique(), "matches,", len(split), "trips")
    parts_by_field(split[split["start_clock"] == "5h"])
    departures(trips[trips["start_clock"] == "5h"], split)
    trip_steps(split)


if __name__ == "__main__":
    main()
