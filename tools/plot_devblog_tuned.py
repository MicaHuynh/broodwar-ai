"""Figures and numbers for the fourth post of the mining series (docs/devlog/07-it-probe-hon.md).

    uv run --project tools python tools/plot_devblog_tuned.py

Reads S20 (lock only, one match per level) and S60, S61, S63 (extra orders tuned per field, three
matches per start position) from data/raw/. Writes the PNG files and the plotted numbers (CSV) to
docs/devlog/img/. The labels are in Vietnamese because the figures go into the post.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analyze_s4 import load
from plot_devblog_lock import busy_by_field
from plot_devblog_mining import CEILING, REACHED, TUNED
from plot_devblog_trip import BACK, BLUE, GREY, GRID, INK, MUTED, ORANGE, save, title

COUNT = {"2h": 21, "5h": 22, "7h": 21, "10h": 22}  # probes in the tuned matches
LOCK_TEXT, TUNED_TEXT = "Chỉ khóa mỏ", "Thêm lệnh cho từng mỏ"


def percent(runs):
    return (runs["gathered"] - runs["gathered_2000"]) / 10 / runs["start_clock"].map(CEILING) * 100


def probes_needed(lock, tuned):
    lock, tuned = lock.assign(percent=percent), tuned.assign(percent=percent)
    assert (tuned.groupby("start_clock").size() == 3).all() and (tuned["percent"] >= REACHED).all()
    rows = []
    for clock, count in COUNT.items():
        levels = lock[lock["start_clock"] == clock].set_index("workers")["percent"].sort_index()
        ours = tuned[tuned["start_clock"] == clock]
        assert (ours["workers"] == count).all()
        rows.append((clock, min(n for n in levels.index if (levels.loc[n:] >= REACHED).all()), count,
                     levels.loc[count], ours["percent"].mean(), ours["percent"].min(), ours["percent"].max()))
    table = pd.DataFrame(rows, columns=["start", "lock_probes", "tuned_probes", "lock_percent", "mean", "min", "max"])
    print(table.round(1).to_string(index=False))

    figure, axes = plt.subplots(figsize=(7.8, 3.5))
    axes.grid(axis="x", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    for y, row in enumerate(table.itertuples()):
        axes.plot([row.tuned_probes, row.lock_probes], [y, y], color=GREY, linewidth=2, zorder=1)
        for value, color, side in ((row.tuned_probes, BLUE, -1), (row.lock_probes, ORANGE, 1)):
            axes.scatter(value, y, s=110, color=color, edgecolor=BACK, linewidth=1.6, zorder=2)
            axes.annotate(f"{value}", (value, y), xytext=(14 * side, 0), textcoords="offset points",
                          ha="center", va="center", fontsize=12, color=INK)
    for color, text in ((BLUE, TUNED_TEXT), (ORANGE, LOCK_TEXT)):
        axes.scatter([], [], s=90, color=color, label=text)
    axes.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.2), ncol=2, frameon=False, handletextpad=0.3)
    axes.set_yticks(range(len(table)), table["start"], fontsize=12, color=INK)
    axes.set(xlim=(19.5, 28.5), ylim=(len(table) - 0.5, -0.5), xticks=range(20, 29, 2), xlabel="Số probe")
    axes.spines["left"].set_visible(False)
    title(axes, "Đạt mức tối đa với 21–22 probe thay vì 26–27", "Số probe ít nhất đạt 99% thu nhập tối đa của base")
    save(figure, "07-so-probe", table)


def away_time(lock, tuned):
    """Every field with two probes: how long a probe is away from it per trip."""
    two = pd.concat([lock.assign(way="lock"), tuned.assign(way="tuned")])
    two = two[two["probes"] == 2].groupby(["way", "start_clock", "rank"], as_index=False)[["busy", "mine", "away", "wait"]].mean()
    print(two.groupby("way")[["busy", "mine", "away", "wait"]].mean().round(1).assign(fields=two.groupby("way").size()).to_string())
    stint = two.loc[two["way"] == "tuned", "mine"].mean()
    print(f"one stint {stint:.1f} frames; fields above it:", two[two["away"] > two["mine"]].groupby("way").size().to_dict())

    figure, axes = plt.subplots(figsize=(7.8, 3.3))
    axes.grid(axis="x", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    axes.axvline(stint, color=MUTED, linewidth=1.2, dashes=(5, 3.5))
    axes.text(stint + 0.6, -0.62, "một lượt đào: 80 frame", color=MUTED, fontsize=10, va="center")
    for y, (way, color) in enumerate((("lock", ORANGE), ("tuned", BLUE))):
        values = two.loc[two["way"] == way, "away"].sort_values().to_numpy()
        spread = np.tile([-0.16, 0.0, 0.16], len(values))[:len(values)]  # only to keep the dots apart
        axes.scatter(values, y + spread, s=70, color=color, edgecolor=BACK, linewidth=1.2, zorder=2)
    axes.set_yticks([0, 1], [LOCK_TEXT, "Thêm lệnh\ncho từng mỏ"], fontsize=11, color=INK)
    axes.set(xlim=(60, 114), ylim=(1.5, -0.85), xlabel="Thời gian ngoài mỏ của một probe mỗi chuyến (frame)")
    axes.spines["left"].set_visible(False)
    title(axes, "Thêm lệnh đưa thời gian ngoài mỏ xuống dưới một lượt đào", "Mỗi chấm là một mỏ có 2 probe, ở bốn vị trí")
    save(figure, "07-ngoai-mo", two)


def main():
    lock, lock_trips = load("2b31657", "S20")
    lock = lock[lock["variant"].str.startswith("lock")]
    loaded = [load(commit, name) for name, commit in TUNED]
    tuned, tuned_trips = (pd.concat(parts) for parts in zip(*loaded))
    probes_needed(lock, tuned)

    same = lock[lock["workers"] == lock["start_clock"].map(COUNT)]
    fields = [busy_by_field(runs, trips[trips["run_id"].isin(runs["run_id"])], 2000, 62000)
              for runs, trips in ((same, lock_trips), (tuned, tuned_trips))]
    for name, table in zip(("lock", "tuned"), fields):
        print(name, table.groupby("probes")[["busy", "mine", "away", "wait"]].mean().round(1).to_string())
    print(fields[0].query("start_clock == '5h'").groupby("rank")[["probes", "busy", "away"]].mean().round(1).to_string())
    print(fields[1].query("start_clock == '5h'").groupby("rank")[["probes", "busy", "away"]].mean().round(1).to_string())
    away_time(*fields)


if __name__ == "__main__":
    main()
