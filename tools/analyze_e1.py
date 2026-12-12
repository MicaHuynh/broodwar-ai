"""E1 (H1): mineral locking against the game's default behaviour, 4 to 18 probes.

    uv run --project tools python tools/analyze_e1.py --commit <git hash of the bot>

Reads data/raw/ only and writes to tools/out/e1/. Thresholds come from experiments/e1-lock.json
and were fixed before the run (docs/decisions/0018). The game repeats itself exactly, so the
spread comes from the four start positions, one match per setting at each.
"""

import argparse
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analyze_e0 import REPO
from analyze_s4 import load

OUT = REPO / "tools" / "out" / "e1"
CLOCKS = ["2h", "5h", "7h", "10h"]


def thresholds():
    text = (REPO / "experiments" / "e1-lock.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]


def verdict(gain, limits):
    if gain.mean() >= limits["confirmGainPercent"] and (gain > 0).all():
        return "confirmed"
    if gain.mean() < limits["rejectGainPercent"]:
        return "rejected"
    return "inconclusive"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    commit = parser.parse_args().commit

    runs, trips = load(commit, "E1")
    missed = runs[runs["gathered"] != runs["gathered_expected"]]
    table = runs.pivot(index="start_clock", columns="variant")
    table = table.reindex(CLOCKS)
    gain = (table["gathered"]["lock"] / table["gathered"]["default"] - 1) * 100

    OUT.mkdir(parents=True, exist_ok=True)
    columns = ["gathered_2000", "gathered_4000", "gathered", "frame_500", "frame_1000", "deliveries", "commands"]
    summary = table[columns].copy()
    summary.columns = [f"{name}_{variant}" for name, variant in summary.columns]
    summary["gain_percent"] = gain.round(2)
    summary.to_csv(OUT / "positions.csv")

    axes = table["gathered"][["default", "lock"]].plot.bar(rot=0)
    axes.set(xlabel="start position", ylabel="minerals at frame 8000", title="E1: default and mineral lock")
    axes.figure.savefig(OUT / "minerals.png", dpi=150, bbox_inches="tight")

    print(f"matches used: {len(runs)}, with missed deliveries: {len(missed)}")
    for name in columns:
        print(f"\n{name}")
        print(table[name].to_string())
    print("\ngain of the lock at frame 8000 (percent)")
    print(gain.round(2).to_string())
    print(f"mean {gain.mean():.2f}, deviation {gain.std():.2f}, H1: {verdict(gain, thresholds())}")
    per_trip = trips.groupby("variant")[["trip_frames", "retargets"]].mean()
    print("\nmean per trip")
    print(per_trip.round(2).to_string())


if __name__ == "__main__":
    main()
