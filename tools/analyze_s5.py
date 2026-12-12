"""S5: how long to wait before ordering the own field again after the detour order.

    uv run --project tools python tools/analyze_s5.py --commit <git hash of the bot>

Reads data/raw/ only and writes to tools/out/s5/. The threshold comes from
experiments/s5-lock.json and was fixed before the run. One match per setting, so the
intervals only describe the trips inside that match.
"""

import argparse
import json
import re

import numpy as np
import pandas as pd

from analyze_e0 import RAW, REPO
from analyze_s4 import load

OUT = REPO / "tools" / "out" / "s5"
BASELINE = "nine-lock"
ORDER = [BASELINE, "pixels-2"] + [f"wait-{x}" for x in range(1, 7)]
DETOUR_RANKS = [1, 3, 5, 6]
MOVED_PIXELS = 8


def threshold():
    text = (REPO / "experiments" / "s5-lock.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]["keepGainPercent"]


def departures(run):
    """Per delivery: frames until the probe has left the Nexus and until it is at its field."""
    folder = RAW / run.run_id
    patches = pd.read_csv(folder / "patches.csv")
    rank = dict(zip(patches["patch_id"], patches["dist_rank"]))
    rows = []
    for _, track in pd.read_csv(folder / "track.csv").groupby("worker_id"):
        x, y, carrying, frame = (track[c].to_numpy() for c in ["x", "y", "carrying", "frame"])
        at_field = track["order"].isin(["WaitForMinerals", "MiningMinerals"]).to_numpy()
        home = rank[track["patch_id"].iloc[0]]
        for start in np.flatnonzero((carrying[:-1] == 1) & (carrying[1:] == 0)) + 1:
            left = np.flatnonzero(np.hypot(x[start:] - x[start], y[start:] - y[start]) >= MOVED_PIXELS)
            arrived = np.flatnonzero(at_field[start:])
            if len(left) and len(arrived):
                rows.append((run.variant, home, frame[start + left[0]] - frame[start],
                             frame[start + arrived[0]] - frame[start]))
    return pd.DataFrame(rows, columns=["variant", "rank", "leave", "arrive"])


def command_gap(run):
    """Most frequent frames between the detour order and the order back to the own field."""
    events = pd.read_csv(RAW / run.run_id / "events.csv")
    commands = events[(events["event"] == "command") & (events["frame"] > 5)]
    gaps = commands.groupby("worker")["frame"].diff()
    gaps = gaps[gaps < 100]
    return int(gaps.mode().iloc[0]) if len(gaps) else None


def trip_intervals(trips, seed=0, samples=2000):
    """Mean, deviation and bootstrap 95% interval of the trip time of each detoured field."""
    random = np.random.default_rng(seed)
    rows = []
    for (rank, variant), group in trips[trips["rank"].isin(DETOUR_RANKS)].groupby(["rank", "variant"]):
        values = group["trip_frames"].to_numpy()
        means = random.choice(values, (samples, len(values))).mean(axis=1)
        low, high = np.percentile(means, [2.5, 97.5])
        rows.append((rank, variant, len(values), values.mean(), values.std(ddof=1), low, high))
    return pd.DataFrame(rows, columns=["rank", "variant", "trips", "mean", "std", "ci_low", "ci_high"])


def by_field(table, column):
    return table.groupby(["rank", "variant"])[column].mean().unstack()[ORDER].loc[DETOUR_RANKS]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    commit = parser.parse_args().commit

    runs, trips = load(commit, "S5")
    minerals = runs.set_index("variant")["gathered"].reindex(ORDER)
    gain = (minerals / minerals[BASELINE] - 1) * 100
    gaps = pd.Series({run.variant: command_gap(run) for run in runs.itertuples()}, dtype="Int64")
    moves = pd.concat([departures(run) for run in runs.itertuples()])
    summary = pd.DataFrame({"minerals": minerals, "gain_percent": gain.round(2), "order_gap": gaps.reindex(ORDER)})

    OUT.mkdir(parents=True, exist_ok=True)
    summary.to_csv(OUT / "summary.csv")
    trip_intervals(trips).to_csv(OUT / "fields.csv", index=False)
    moves.to_csv(OUT / "departures.csv", index=False)

    print(f"matches used: {len(runs)}")
    print(summary.to_string())
    for title, table, column in [("mean trip (frames)", trips, "trip_frames"),
                                 ("frames from delivery until off the Nexus", moves, "leave"),
                                 ("frames from delivery until at the field", moves, "arrive")]:
        print(f"\n{title}, fields with a detour by distance rank")
        print(by_field(table, column).round(1).T.to_string())
    keep = threshold()
    print(f"\nsettings that reach +{keep}%:", list(gain[gain >= keep].index) or "none")


if __name__ == "__main__":
    main()
