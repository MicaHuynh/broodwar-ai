"""Figures for the first devblog post on mining (docs/devlog/03-bao-nhieu-probe.md).

    uv run --project tools python tools/plot_devblog_mining.py

Reads data/raw/ only. Writes the PNG files and the plotted numbers (CSV) to docs/devlog/img/.
The labels are in Vietnamese because the figures go into the post.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch

from analyze_e0 import RAW, REPO
from analyze_e0 import load as load_e0
from analyze_s4 import load

OUT = REPO / "docs" / "devlog" / "img"
CLOCKS = ["2h", "5h", "7h", "10h"]
CEILING = {"2h": 5345.6, "5h": 5397.2, "7h": 5392.0, "10h": 5389.6}  # docs/decisions/0033
REACHED = 99.0  # percent of the ceiling
TUNED = [("S63", "c57141e"), ("S60", "99615aa"), ("S61", "012d651")]  # docs/decisions/0075, 0076, 0078
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, ORANGE = "#257de0", "#f47230"
RAMP = LinearSegmentedColormap.from_list("blue", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])

plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 11, "text.color": INK, "axes.edgecolor": GRID,
    "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False, "xtick.major.size": 0, "ytick.major.size": 0,
})


def save(figure, name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    data.to_csv(OUT / f"{name}.csv", index=False)
    figure.savefig(OUT / f"{name}.png", dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def title(axes, text, note):
    axes.set_title(text, loc="left", fontsize=14, fontweight="semibold", pad=28 + 15 * note.count("\n"))
    axes.text(0, 1.02, note, transform=axes.transAxes, color=MUTED, fontsize=10, va="bottom")


def field_map():
    """The 5h base: how long one round trip takes at every field."""
    runs, trips = load_e0("025f6ad")
    runs = runs[(runs["excluded"] == "") & (runs["start_clock"] == "5h") & runs["variant"].str.startswith("one-per-patch")]
    trips = trips[trips["run_id"].isin(runs["run_id"])]
    frames = trips.groupby(["patch_tile_x", "patch_tile_y"])["trip_frames"].median().rename("trip_frames").reset_index()
    fields = pd.read_csv(RAW / runs["run_id"].iloc[0] / "patches.csv").merge(
        frames, left_on=["tile_x", "tile_y"], right_on=["patch_tile_x", "patch_tile_y"])
    nexus = (3808, 3824)  # centre of the Nexus at 5h (tools/stall_map.py)

    figure, axes = plt.subplots(figsize=(6.2, 6.6))
    low, high = fields["trip_frames"].min(), fields["trip_frames"].max()
    axes.add_patch(FancyBboxPatch((nexus[0] - 56, nexus[1] - 39), 112, 78, boxstyle="round,pad=0,rounding_size=6",
                                  facecolor="#efefef", edgecolor="none"))
    axes.text(*nexus, "Nexus", ha="center", va="center", color=MUTED)
    for field in fields.itertuples():
        shade = (field.trip_frames - low) / (high - low)
        axes.add_patch(FancyBboxPatch((field.px_x - 31, field.px_y - 15), 62, 30, boxstyle="round,pad=0,rounding_size=4",
                                      facecolor=RAMP(0.1 + 0.8 * shade), edgecolor="none"))
        axes.text(field.px_x, field.px_y, f"{field.trip_frames:.0f}", ha="center", va="center", fontsize=11,
                  color="white" if shade > 0.45 else INK)
        axes.text(field.px_x + 38, field.px_y, f"#{field.dist_rank}", ha="left", va="center", fontsize=9, color=MUTED)
    axes.set_xlim(nexus[0] - 70, fields["px_x"].max() + 70)
    axes.set_ylim(fields["px_y"].max() + 30, fields["px_y"].min() - 30)  # screen coordinates
    axes.set_aspect("equal")
    axes.axis("off")
    title(axes, "Cùng khoảng cách, mỗi mỏ một tốc độ",
          "Số frame một chuyến ở từng mỏ, căn 5h (trung vị)\nMỏ #1, #2 và #3 cách Nexus bằng nhau")
    save(figure, "03-chuyen-theo-mo", fields[["dist_rank", "edge_dist", "px_x", "px_y", "trip_frames"]])
    print(len(runs), "matches in the field map")
    print(fields[["dist_rank", "edge_dist", "trip_frames"]].to_string(index=False))


def income_curve():
    runs, _ = load("47ed3c8", "E2")
    runs = runs.assign(income=runs["gathered"] - runs["gathered_2000"])
    by_level = runs.groupby("workers")["income"].agg(["mean", "min", "max", "size"]).reset_index()

    figure, axes = plt.subplots(figsize=(7.6, 4.6))
    axes.grid(axis="y", color=GRID, linewidth=1)
    axes.set_axisbelow(True)
    for count, text in ((9, "1 probe\nmỗi mỏ"), (18, "2 probe\nmỗi mỏ"), (27, "3 probe\nmỗi mỏ")):
        axes.axvline(count, color=MUTED, linewidth=1.2, dashes=(5, 3.5))
        axes.text(count + 0.4, 120, text, color=MUTED, fontsize=10, va="bottom")
    axes.plot(by_level["workers"], by_level["mean"], color=BLUE, linewidth=2, marker="o", markersize=8,
              markeredgecolor="white", markeredgewidth=1.6)
    for count in (18, 27, 36):
        value = by_level.set_index("workers").loc[count, "mean"]
        axes.annotate(f"{value:.0f}", (count, value), xytext=(-6, 9), textcoords="offset points", ha="right")
    axes.set_xlim(0, 38)
    axes.set_ylim(0, 6000)
    axes.set_xticks([4, 9, 18, 27, 36])
    axes.set_xlabel("Số probe")
    title(axes, "Thu nhập gãy ở 18 probe và phẳng từ 27",
          "Khoáng đào được từ frame 2000 đến 8000, chỉ khóa mỏ, trung bình 4 vị trí")
    save(figure, "03-thu-nhap-theo-probe", by_level)
    print(len(runs), "matches in the income curve")


def percent(runs):
    per_6000 = (runs["gathered"] - runs["gathered_2000"]) / 10
    return per_6000 / runs["start_clock"].map(CEILING) * 100


def probes_needed():
    lock, _ = load("2b31657", "S20")
    lock = lock[lock["variant"].str.startswith("lock")].assign(percent=percent)
    tuned = pd.concat([load(commit, name)[0] for name, commit in TUNED]).assign(percent=percent)
    assert (tuned.groupby("start_clock").size() == 3).all() and (tuned["percent"] >= REACHED).all()

    rows = []
    for clock in CLOCKS:
        levels = lock[lock["start_clock"] == clock].set_index("workers")["percent"].sort_index()
        # The smallest count from which every level up to 27 reaches the ceiling (docs/decisions/0034).
        needed = min(n for n in levels.index if (levels.loc[n:] >= REACHED).all())
        ours = tuned[tuned["start_clock"] == clock]
        count = int(ours["workers"].iloc[0])
        rows.append((clock, needed, count, levels.loc[count], ours["percent"].mean(), ours["percent"].min(), ours["percent"].max()))
    table = pd.DataFrame(rows, columns=["start", "lock_probes", "tuned_probes", "lock_percent_at_tuned_probes",
                                        "tuned_percent_mean", "tuned_percent_min", "tuned_percent_max"])

    figure, axes = plt.subplots(figsize=(7.6, 3.6))
    axes.grid(axis="x", color=GRID, linewidth=1)
    axes.set_axisbelow(True)
    for y, row in enumerate(table.itertuples()):
        axes.plot([row.tuned_probes, row.lock_probes], [y, y], color="#cfcfcf", linewidth=2, zorder=1)
        for value, colour, side in ((row.tuned_probes, BLUE, -1), (row.lock_probes, ORANGE, 1)):
            axes.scatter(value, y, s=110, color=colour, edgecolor="white", linewidth=1.6, zorder=2)
            axes.annotate(f"{value}", (value, y), xytext=(13 * side, 0), textcoords="offset points",
                          ha="center", va="center", fontsize=12)
    for colour, text in ((BLUE, "Chỉnh đường đi từng mỏ"), (ORANGE, "Chỉ khóa mỏ")):
        axes.scatter([], [], s=90, color=colour, label=text)
    axes.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.16), ncol=2, frameon=False, handletextpad=0.3)
    axes.set_yticks(range(len(table)), table["start"], fontsize=12, color=INK)
    axes.set_ylim(len(table) - 0.5, -0.5)
    axes.set_xlim(17.5, 28.5)
    axes.set_xticks([18, 20, 22, 24, 26, 28])
    axes.spines["left"].set_visible(False)
    title(axes, "Đạt gần trần với 21–22 probe thay vì 26–27",
          "Số probe ít nhất đạt 99% trần thu nhập, bốn vị trí trên Circuit Breaker")
    save(figure, "03-so-probe-can", table)
    print(table.round(2).to_string(index=False))


if __name__ == "__main__":
    field_map()
    income_curve()
    probes_needed()
