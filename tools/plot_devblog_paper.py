"""Figures and numbers for the fifth post of the mining series (docs/devlog/08-so-voi-bai-bao.md).

    uv run --project tools python tools/plot_devblog_paper.py

Reads S58 (20 matches per method, 2h Astral Balance, SCV build-up, docs/decisions/0072) and the two
per-frame matches of S51 (16 placed SCV or probes, lock only, docs/decisions/0064) from data/raw/.
Writes the PNG files and the plotted numbers (CSV) to docs/devlog/img/. The labels are in Vietnamese
because the figures go into the post.
"""

import numpy as np
import pandas as pd

from analyze_e0 import RAW
from analyze_s4 import load
from plot_devblog_trip import BACK, BLUE, GREY, GRID, INK, MUTED, ORANGE, TEAL, VIOLET, plt, save, title

S58_COMMIT = "cd5c868"
S51 = {"SCV": "20261215-004948-066", "Probe": "20261215-005002-715"}
METHODS = [  # variant, label, colour
    ("lock", "Khóa mỏ", ORANGE),
    ("coop", "Cách của bài báo", GREY),
    ("coop-return", "Bài báo + trả hàng\ncủa tôi", GREY),
    ("tuned", "Cách của tôi", BLUE),
]
RANK = 5  # a field where the probe keeps top speed until about 16 px and the SCV brakes from about 47 px (0064)


def compare():
    runs, _ = load(S58_COMMIT, "S58")
    runs = runs[runs["experiment"] == "S58"]
    table = runs.groupby("variant")["gathered"].agg(["size", "mean", "std", "min", "max"]).loc[[m[0] for m in METHODS]]
    assert (table["size"] == 20).all()
    table["vs_lock"] = 100 * (table["mean"] / table.loc["lock", "mean"] - 1)
    table["vs_paper"] = 100 * (table["mean"] / table.loc["coop", "mean"] - 1)
    print(table.round(2).to_string())

    figure, axes = plt.subplots(figsize=(7.8, 3.6))
    axes.grid(axis="x", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    rng = np.random.default_rng(58)
    for y, (variant, _, color) in enumerate(METHODS):
        values = runs.loc[runs["variant"] == variant, "gathered"].to_numpy()
        axes.scatter(values, y + rng.uniform(-0.17, 0.17, len(values)), s=34, color=color, alpha=0.75,
                     edgecolor=BACK, linewidth=0.8, zorder=2)
        mean = values.mean()
        axes.plot([mean, mean], [y - 0.32, y + 0.32], color=INK, linewidth=2.2, zorder=3)
        axes.annotate(f"{mean:,.0f}".replace(",", "."), (mean, y - 0.32), xytext=(0, 3), textcoords="offset points",
                      ha="center", va="bottom", fontsize=10, color=INK)
    axes.set_yticks(range(len(METHODS)), [m[1] for m in METHODS], fontsize=11, color=INK)
    axes.set(xlim=(4370, 4740), ylim=(len(METHODS) - 0.5, -0.75), xlabel="Khoáng đã đào tới frame 8000")
    axes.xaxis.set_major_formatter(lambda v, _: f"{v:,.0f}".replace(",", "."))
    axes.spines["left"].set_visible(False)
    title(axes, "Cách của tôi hơn cách tốt nhất của bài báo 3,5%",
          "Base 2h Astral Balance, xây SCV từ 4 lên 18; mỗi chấm một trận, vạch trắng là trung bình")
    save(figure, "08-so-sanh", table.reset_index())


def return_legs(run_id, worker, rank):
    """Speed against distance to the delivery point, every trip back from the field of rank RANK."""
    track = pd.read_csv(RAW / run_id / "track.csv").sort_values(["worker_id", "frame"])
    ranks = pd.read_csv(RAW / run_id / "patches.csv").set_index("patch_id")["dist_rank"]
    rows = []
    for worker_id, group in track.groupby("worker_id"):
        carry, order = group["carrying"].to_numpy(), group["order"].to_numpy()
        frame, patch = group["frame"].to_numpy(), group["patch_id"].to_numpy()
        x, y = group["x"].to_numpy(), group["y"].to_numpy()
        target_x, target_y = group["move_x"].to_numpy(), group["move_y"].to_numpy()
        speed = np.hypot(group["vx"].to_numpy(), group["vy"].to_numpy())
        for end in np.where((carry[:-1] == 1) & (carry[1:] == 0))[0] + 1:
            if not 2000 < frame[end] < 8000 or ranks.get(patch[end]) != rank:
                continue
            start = end - 1
            while start > 0 and order[start - 1] == "ReturnMinerals":
                start -= 1
            tx, ty = target_x[end - 1], target_y[end - 1]
            for k in range(start, end):
                rows.append((worker, f"{worker_id}-{frame[end]}", frame[k] - frame[end - 1],
                             float(np.hypot(x[k] - tx, y[k] - ty)), speed[k]))
    return pd.DataFrame(rows, columns=["worker", "trip", "frame_before", "distance", "speed"])


def braking(rank=RANK, name="08-phanh"):
    legs = pd.concat([return_legs(run, worker, rank) for worker, run in S51.items()])
    figure, axes = plt.subplots(figsize=(7.8, 3.6))
    axes.grid(color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    summary = []
    for worker, color, label in (("Probe", TEAL, "Probe (Nexus)"), ("SCV", VIOLET, "SCV (Command Center)")):
        mine = legs[(legs["worker"] == worker) & (legs["distance"] <= 90)]
        for _, trip in mine.groupby("trip"):
            axes.plot(trip["distance"], trip["speed"], color=color, alpha=0.18, linewidth=1)
        bins = mine.assign(bin=(mine["distance"] // 4) * 4 + 2).groupby("bin")["speed"].median()
        axes.plot(bins.index, bins.to_numpy(), color=color, linewidth=2.4, label=label)
        frames = mine.groupby("trip")["frame_before"].min().abs() + 1
        summary.append((worker, mine["trip"].nunique(), frames.median()))
        print(f"{worker}: {mine['trip'].nunique()} trips, median frames on the way back {frames.median():.0f}")
    axes.set(xlim=(90, 0), ylim=(0, 5.6), xlabel="Còn cách chỗ giao hàng (pixel)", ylabel="Tốc độ (pixel mỗi frame)")
    axes.legend(loc="lower left", frameon=False)
    title(axes, "SCV phanh từ xa, probe chạy hết tốc tới sát Nexus",
          f"Đường về từ mỏ hạng {rank}, base 2h Astral Balance; đường mảnh: một chuyến, đường đậm: trung vị")
    save(figure, name, legs)
    return pd.DataFrame(summary, columns=["worker", "trips", "median_frames"])


if __name__ == "__main__":
    compare()
    braking()
