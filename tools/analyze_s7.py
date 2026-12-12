"""S7: can a waypoint make the probe of field 6 go there on a diagonal?

    uv run --project tools python tools/analyze_s7.py --commit <hash> [--prefix solo-]

--prefix solo- picks the matches with a single probe on the field, which cannot bump into others.

Reads data/raw/ only and writes to tools/out/s7/. The threshold comes from
experiments/s7-current.json and was fixed before the run. One match per setting.
The path is measured from the delivery to the first frame the probe is at its field.
"""

import argparse
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analyze_e0 import RAW, REPO
from analyze_s4 import load

OUT = REPO / "tools" / "out" / "s7"
DIAGONAL_PX = 20  # a path this close to the straight line counts as diagonal
FIELD = 6


def threshold():
    text = (REPO / "experiments" / "s7-current.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]["betterTripFrames"]


def paths(run):
    """One frame of positions per delivery of the probe on the studied field."""
    folder = RAW / run.run_id
    patches = pd.read_csv(folder / "patches.csv")
    patch = patches.loc[patches["dist_rank"] == FIELD, "patch_id"].iloc[0]
    track = pd.read_csv(folder / "track.csv")
    track = track[track["patch_id"] == patch].reset_index(drop=True)
    carrying = track["carrying"].to_numpy()
    at_field = track["order"].isin(["WaitForMinerals", "MiningMinerals"]).to_numpy()
    for start in np.flatnonzero((carrying[:-1] == 1) & (carrying[1:] == 0)) + 1:
        arrived = np.flatnonzero(at_field[start:])
        if len(arrived):
            yield track.iloc[start:start + arrived[0] + 1]


def measure(part):
    x, y = part["x"].to_numpy(float), part["y"].to_numpy(float)
    length = np.hypot(np.diff(x), np.diff(y)).sum()
    straight = np.hypot(x[-1] - x[0], y[-1] - y[0])
    # Largest distance of the path from the straight line between its two ends.
    off = np.abs((x - x[0]) * (y[-1] - y[0]) - (y - y[0]) * (x[-1] - x[0])).max() / straight
    return len(part) - 1, length, straight, off


def mining_frames(run):
    """Mean frames from the start of mining until the minerals are picked up."""
    folder = RAW / run.run_id
    patches = pd.read_csv(folder / "patches.csv")
    patch = patches.loc[patches["dist_rank"] == FIELD, "patch_id"].iloc[0]
    track = pd.read_csv(folder / "track.csv")
    track = track[track["patch_id"] == patch].reset_index(drop=True)
    mining = (track["order"] == "MiningMinerals").to_numpy()
    carrying = track["carrying"].to_numpy()
    starts = np.flatnonzero(mining[1:] & ~mining[:-1]) + 1
    pickups = np.flatnonzero((carrying[:-1] == 0) & (carrying[1:] == 1)) + 1
    return np.mean([pickups[pickups > s][0] - s for s in starts if (pickups > s).any()])


def draw(examples, name):
    figure, axes = plt.subplots(figsize=(6, 5))
    for label, part in examples.items():
        axes.plot(part["x"], part["y"], marker=".", label=label)
    axes.set(xlabel="x (px)", ylabel="y (px)", title="Field 6, delivery to arrival (one trip each)")
    axes.set_aspect("equal")
    axes.invert_yaxis()
    axes.legend()
    figure.savefig(OUT / f"{name}.png", dpi=150, bbox_inches="tight")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    parser.add_argument("--prefix", default="", help="variant name prefix, such as solo-")
    args = parser.parse_args()
    baseline = args.prefix + "current"

    runs, trips = load(args.commit, "S7")
    rows, examples = [], {}
    for run in runs.itertuples():
        parts = list(paths(run))
        arrive, length, straight, off = np.array([measure(p) for p in parts]).mean(axis=0)
        trip = trips[(trips["variant"] == run.variant) & (trips["rank"] == FIELD)]["trip_frames"]
        rows.append((run.variant, run.gathered, len(trip), trip.mean(), arrive, mining_frames(run), length, straight, off))
        examples[run.variant] = parts[len(parts) // 2]

    table = pd.DataFrame(rows, columns=["variant", "minerals", "trips", "trip_mean", "arrive_frames", "mining_frames",
                                        "path_px", "straight_px", "off_line_px"]).set_index("variant")
    table = table.sort_values("trip_mean")
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / f"{args.prefix}variants.csv")

    diagonal = table[table["off_line_px"] < DIAGONAL_PX].index
    shown = {name: examples[name] for name in [baseline, *diagonal[:1]]}
    pd.concat([part.assign(variant=name) for name, part in shown.items()]).to_csv(
        OUT / f"{args.prefix}paths.csv", index=False)
    draw(shown, f"{args.prefix}paths")

    print(f"matches used: {len(runs)}")
    print(table.round(1).to_string())
    base = table.loc[baseline]
    works = table[(table["trip_mean"] <= base["trip_mean"] - threshold()) & (table["minerals"] >= base["minerals"])]
    print("\nroutes that pass the threshold:", list(works.index) or "none")

if __name__ == "__main__":
    main()
