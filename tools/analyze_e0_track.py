"""E0 track.csv: where the frames of a trip go, including turning.

    uv run --project tools python tools/analyze_e0_track.py --commit <git hash of the bot>

Uses the matches that analyze_e0.py accepts and writes to tools/out/e0/. Exploratory: no
thresholds were fixed for these numbers. The segments of one trip add up to the trip time.
"""

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analyze_e0 import OUT, PATCH, RAW, load

SEGMENTS = [
    "depot_start",    # delivery until the probe leaves (2 px from where it delivered)
    "travel_out",     # until it reaches the spot it mines from
    "patch_settle",   # standing there until the mining order starts
    "mine_count",     # the order timer counting down
    "mine_tail",      # still mining after the timer reached zero
    "patch_start",    # until it leaves the patch
    "travel_back",    # until it reaches the spot it delivers from
    "depot_settle",   # standing there until the minerals are gone
]
LEFT_PIXELS = 2
# Frames of the mining order besides the tail: one before the timer starts and 75 counting down.
MINE_BASE_FRAMES = 76


def turn_degrees(angles):
    """Total turning along a series of facings, in degrees."""
    steps = np.angle(np.exp(1j * np.diff(angles)))
    return np.degrees(np.abs(steps).sum())


def first_at_least(mask, default):
    found = np.flatnonzero(mask)
    return int(found[0]) if len(found) else default


def split_trip(part):
    """part: track rows from one delivery frame to the next, both included."""
    x, y, angle = part["x"].to_numpy(), part["y"].to_numpy(), part["angle"].to_numpy()
    mining = (part["order"] == "MiningMinerals").to_numpy()
    last = len(part) - 1
    mine_start = first_at_least(mining, -1)
    if mine_start <= 0:
        return None
    mine_end = mine_start + first_at_least(~mining[mine_start:], last - mine_start)

    def moved_from(i):
        return np.hypot(x - x[i], y - y[i]) >= LEFT_PIXELS

    def at(i):
        return (x == x[i]) & (y == y[i])

    left_depot = first_at_least(moved_from(0)[:mine_start], mine_start)
    at_patch = left_depot + first_at_least(at(mine_start)[left_depot : mine_start + 1], 0)
    left_patch = mine_end + first_at_least(moved_from(mine_end)[mine_end:], last - mine_end)
    at_depot = left_patch + first_at_least(at(last)[left_patch:], 0)

    marks = [0, left_depot, at_patch, mine_start, mine_start + MINE_BASE_FRAMES, mine_end,
             left_patch, at_depot, last]
    values = dict(zip(SEGMENTS, np.diff(marks)))
    values["turn_at_depot"] = turn_degrees(angle[0 : min(left_depot + 4, last) + 1])
    values["turn_at_arrival"] = turn_degrees(angle[mine_start - 1 : mine_start + 1])
    values["turn_at_patch_leave"] = turn_degrees(angle[mine_end - 1 : min(left_patch + 4, last) + 1])
    return values


def split_all(runs, trips):
    rows = []
    for run_id, group in trips.groupby("run_id"):
        track = pd.read_csv(RAW / run_id / "track.csv")
        by_worker = {w: t.set_index("frame", drop=False) for w, t in track.groupby("worker_id")}
        for trip in group.itertuples():
            values = split_trip(by_worker[trip.worker_id].loc[trip.start_frame : trip.end_frame])
            if values is None:
                continue
            values.update({c: getattr(trip, c) for c in PATCH + ["run_id", "worker_id", "trip_frames", "edge_dist"]})
            rows.append(values)
    return pd.DataFrame(rows)


def shares(fields):
    """Share of the between-field differences in trip time that each segment carries (adds to 1)."""
    total = fields["trip_frames"]
    return {s: np.cov(fields[s], total)[0, 1] / total.var() for s in SEGMENTS}


def plot(fields):
    fields = fields.sort_values(["start_clock", "trip_frames"]).reset_index(drop=True)
    figure, axes = plt.subplots(figsize=(12, 6.5))
    bottom = np.zeros(len(fields))
    for segment in SEGMENTS:
        axes.bar(fields.index, fields[segment], bottom=bottom, label=segment, width=0.8)
        bottom += fields[segment].to_numpy()
    axes.set_xticks(fields.index, fields["start_clock"], rotation=90, fontsize=7)
    axes.set_xlabel("mineral fields, grouped by start position, fastest first")
    axes.set_ylabel("mean frames per trip")
    axes.set_title("E0: where the frames of a trip go")
    axes.legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.17))
    figure.tight_layout()
    figure.savefig(OUT / "trip_segments.png", dpi=150)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the batch")
    commit = parser.parse_args().commit

    runs, trips = load(commit)
    locked = trips[trips["variant"] == "one-per-patch-lab"]
    split = split_all(runs, locked)
    assert (split[SEGMENTS].sum(axis=1) == split["trip_frames"]).all(), "segments do not add up"

    columns = SEGMENTS + ["trip_frames", "turn_at_depot", "turn_at_arrival", "turn_at_patch_leave"]
    fields = split.groupby(PATCH + ["edge_dist"])[columns].mean().reset_index()
    OUT.mkdir(parents=True, exist_ok=True)
    fields.to_csv(OUT / "segments.csv", index=False)
    plot(fields)

    print(f"bot {commit}: {split['run_id'].nunique()} matches, {len(split)} trips, {len(fields)} fields")
    print("segment        mean  min-field  max-field  share of field differences")
    for segment, share in shares(fields).items():
        print(f"{segment:13s} {split[segment].mean():5.1f} {fields[segment].min():10.1f} "
              f"{fields[segment].max():10.1f} {share:10.2f}")
    print("mine_tail values:", split["mine_tail"].value_counts(normalize=True).round(3).head(8).to_dict())
    turn = split["turn_at_arrival"]
    print("turn at arrival (deg):", turn.round(0).value_counts(normalize=True).head(8).round(2).to_dict())
    print("mine_tail by turn at arrival:",
          split.groupby(pd.cut(turn, [-1, 1, 30, 60, 90, 181]), observed=True)["mine_tail"]
          .agg(["mean", "count"]).round(2).to_dict("index"))
    print("correlation of field means with trip time:",
          {c: round(float(np.corrcoef(fields[c], fields["trip_frames"])[0, 1]), 2)
           for c in ["edge_dist", "turn_at_depot", "turn_at_arrival", "turn_at_patch_leave"]})


if __name__ == "__main__":
    main()
