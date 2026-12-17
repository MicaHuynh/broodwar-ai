"""Figures and numbers for the third post of the mining series (docs/devlog/06-khoa-mo.md).

    uv run --project tools python tools/plot_devblog_lock.py

Reads E1 (field lock against the game's own behaviour), E2 (income by probe count), S19 (ceiling)
and S20 (long matches with 20 to 27 probes, lock only) from data/raw/. Writes the PNG files and the
plotted numbers (CSV) to docs/devlog/img/ and prints every other number used in the post. The labels
are in Vietnamese because the figures go into the post.
"""

import matplotlib.pyplot as plt
import pandas as pd

from analyze_e0 import RAW
from analyze_s4 import load
from plot_devblog_mining import CEILING, REACHED
from plot_devblog_trip import BLUE, GREY, GRID, INK, MUTED, ORANGE, TEAL, VIOLET, save, title

FIELDS = 9
LATE = 4000  # E1: the matches have most of their 18 probes from here on


def stints(trips):
    """Start and end frame of the mining part of every trip."""
    end = trips["end_frame"] - trips["return_frames"]
    return trips.assign(mine_start=end - trips["mine_frames"], mine_end=end)


def busy_by_field(runs, trips, first, last):
    rows = []
    for (run_id, rank), group in stints(trips).groupby(["run_id", "rank"]):
        inside = group[(group["mine_end"] > first) & (group["mine_start"] < last)]
        mined = (inside["mine_end"].clip(upper=last) - inside["mine_start"].clip(lower=first)).sum()
        away = inside["trip_frames"] - inside["mine_frames"] - inside["wait_frames"]
        rows.append((run_id, rank, inside["worker_id"].nunique(), mined / (last - first) * 100,
                     inside["mine_frames"].mean(), away.mean(), inside["wait_frames"].mean()))
    table = pd.DataFrame(rows, columns=["run_id", "rank", "probes", "busy", "mine", "away", "wait"])
    return table.merge(runs[["run_id", "start_clock", "workers"]], on="run_id")


def switching():
    """E1: how often a probe mines another field than in its previous trip, and how busy the fields are."""
    runs, _ = load("36a55fc", "E1")
    rows = []
    for run in runs.itertuples():
        events = pd.read_csv(RAW / run.run_id / "events.csv")
        orders = events[events["event"] == "order"].sort_values(["worker", "frame"], kind="stable")
        orders = orders.assign(until=orders.groupby("worker")["frame"].shift(-1).fillna(run.frames))
        mining = orders[(orders["order"] == "MiningMinerals") & (orders["target_id"] >= 0)]
        before = mining.groupby("worker")["target_id"].shift()
        late = (mining["frame"] > LATE) & before.notna()  # a probe's first stint has nothing to compare with
        mined = (mining["until"] - mining["frame"].clip(lower=LATE))[mining["until"] > LATE].sum()
        rows.append((run.variant, run.start_clock, run.gathered, (mining["target_id"] != before)[late].mean() * 100,
                     mining[late].groupby("worker")["target_id"].nunique().mean(),
                     mined / (FIELDS * (run.frames - LATE)) * 100))
    table = pd.DataFrame(rows, columns=["variant", "start", "gathered", "switched", "fields_per_probe", "busy"])
    print(table.round(1).to_string(index=False))
    print(table.groupby("variant")[["switched", "fields_per_probe", "busy"]].mean().round(1).to_string())


def income_curve():
    runs, _ = load("47ed3c8", "E2")
    income = (runs["gathered"] - runs["gathered_2000"]).groupby(runs["workers"]).agg(["mean", "min", "max", "size"]).reset_index()
    values = income.set_index("workers")["mean"]
    figure, axes = plt.subplots(figsize=(7.8, 4.4))
    axes.grid(axis="y", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    for count, text in ((9, "1 probe\nmỗi mỏ"), (18, "2 probe\nmỗi mỏ"), (27, "3 probe\nmỗi mỏ")):
        axes.axvline(count, color=MUTED, linewidth=1, dashes=(5, 3.5))
        axes.text(count + 0.4, 120, text, color=MUTED, fontsize=10, va="bottom")
    axes.plot(income["workers"], income["mean"], color=BLUE, linewidth=2, marker="o", markersize=7)
    for count in (9, 18, 27, 36):
        axes.annotate(f"{values[count]:,.0f}".replace(",", "."), (count, values[count]), xytext=(-6, 9),
                      textcoords="offset points", ha="right", color=INK, fontweight="semibold")
    axes.set(xlim=(0, 38), ylim=(0, 6000), xticks=[4, 9, 18, 27, 36], xlabel="Số probe", ylabel="Khoáng")
    axes.set_yticks(range(0, 6001, 1000), [f"{v:,}".replace(",", ".") for v in range(0, 6001, 1000)])
    title(axes, "Thu nhập tăng chậm hẳn sau 18 probe và phẳng từ 27",
          "Khoáng đào được từ frame 2.000 tới 8.000, khóa mỏ, trung bình 4 vị trí")
    save(figure, "06-thu-nhap", income)
    print(len(runs), "matches in the income curve")


def field_timeline(runs, trips, rank=4, start="5h", first=30000, length=720):
    """Who mines at one field, with two probes and with three probes locked to it."""
    figure, rows = plt.figure(figsize=(8, 3.6)), []
    axes = figure.add_subplot()
    for y, count in ((0, 2), (1, 3)):
        # The third probes go to the near fields first: field #4 gets one at 22 probes.
        run = runs[(runs["start_clock"] == start) & (runs["workers"] == (21 if count == 2 else 22))].iloc[0]
        part = stints(trips[(trips["run_id"] == run["run_id"]) & (trips["rank"] == rank)])
        part = part[(part["mine_end"] > first) & (part["mine_start"] < first + length)].sort_values("mine_start")
        workers = list(dict.fromkeys(part["worker_id"]))
        assert len(workers) == count
        for stint in part.itertuples():
            left, right = max(stint.mine_start, first) - first, min(stint.mine_end, first + length) - first
            color = (BLUE, TEAL, VIOLET)[workers.index(stint.worker_id)]
            axes.barh(y, right - left, left=left, height=0.5, color=color, edgecolor=axes.get_facecolor(), linewidth=1)
            if right - left > 40:
                axes.text((left + right) / 2, y, "ABC"[workers.index(stint.worker_id)], ha="center", va="center", color="white")
            rows.append((count, "ABC"[workers.index(stint.worker_id)], left, right))
        ends = [row[3] for row in rows if row[0] == count]
        starts = [row[2] for row in rows if row[0] == count]
        for left, right in zip(ends, starts[1:]):
            if right > left:
                axes.barh(y, right - left, left=left, height=0.5, color=ORANGE)
    axes.barh(0, 0, color=ORANGE, label="Mỏ trống")
    axes.legend(frameon=False, loc="upper right", bbox_to_anchor=(1, 1.2), handlelength=1)
    axes.set_yticks([0, 1], ["2 probe", "3 probe"], color=INK)
    axes.set(xlim=(0, length), ylim=(1.5, -0.5), xlabel="Frame")
    axes.spines["left"].set_visible(False)
    title(axes, f"Mỏ #{rank} ở base {start}: ai đang đào", "Mỗi ô là một lượt đào của một probe, 720 frame (30 giây)")
    save(figure, "06-mot-mo", pd.DataFrame(rows, columns=["probes", "probe", "from_frame", "to_frame"]))


def levels(runs):
    runs = runs.assign(percent=(runs["gathered"] - runs["gathered_2000"]) / 10 / runs["start_clock"].map(CEILING) * 100)
    table = runs.pivot(index="workers", columns="start_clock", values="percent")[list(CEILING)]
    print(table.assign(mean=table.mean(axis=1)).round(2).to_string())
    print("reached", {start: int(min(n for n in table.index if (table[start].loc[n:] >= REACHED).all())) for start in table})


def main():
    switching()
    income_curve()
    runs, trips = load("2b31657", "S20")
    runs = runs[runs["variant"].str.startswith("lock")]
    trips = trips[trips["run_id"].isin(runs["run_id"])]
    busy = busy_by_field(runs, trips, 2000, 62000)
    columns = ["busy", "mine", "away", "wait"]
    print(busy.groupby("probes")[columns].mean().round(2).assign(
        low=busy.groupby("probes")["busy"].min(), high=busy.groupby("probes")["busy"].max(), n=busy.groupby("probes").size()).to_string())
    two = busy[(busy["probes"] == 2) & (busy["start_clock"] == "5h")]
    print(two.groupby("rank")[columns].agg("mean").round(1).to_string())
    field_timeline(runs, trips)
    levels(runs)


if __name__ == "__main__":
    main()
