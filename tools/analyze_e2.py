"""E2 (H2): income against the number of probes, four start positions.

    uv run --project tools python tools/analyze_e2.py --commit <git hash of the bot>

Reads data/raw/ only and writes to tools/out/e2/. Income is the minerals gathered from frame
2000 to 8000. Thresholds come from experiments/e2-w04.json and were fixed before the run
(docs/decisions/0020).
"""

import argparse
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from analyze_e0 import RAW, REPO
from analyze_s4 import load

OUT = REPO / "tools" / "out" / "e2"
CLOCKS = ["2h", "5h", "7h", "10h"]
FIELDS = 9
FRAMES = 6000  # length of the measured window


def thresholds():
    text = (REPO / "experiments" / "e2-w04.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]


def verdict(gain, limits):
    if gain.mean() < limits["confirmBelowPercent"]:
        return "confirmed"
    if gain.mean() > limits["rejectAbovePercent"]:
        return "rejected"
    return "inconclusive"


def lowest_patch_left(runs):
    """Fewest minerals left in any field, to be sure none ran dry."""
    left = []
    for run in runs.itertuples():
        patches = pd.read_csv(RAW / run.run_id / "patches.csv")
        trips = pd.read_csv(RAW / run.run_id / "trips.csv")
        mined = trips.groupby("patch_id").size() * 8
        left.append((patches.set_index("patch_id")["initial_resources"] - mined).min())
    return min(left)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    commit = parser.parse_args().commit

    runs, trips = load(commit, "E2")
    runs = runs.assign(income=runs["gathered"] - runs["gathered_2000"])
    income = runs.pivot(index="workers", columns="start_clock", values="income")[CLOCKS]
    table = income.assign(mean=income.mean(axis=1), deviation=income.std(axis=1))
    table["per_probe"] = table["mean"] / table.index
    # Minerals per minute at 24 game frames a second.
    table["per_minute"] = table["mean"] / FRAMES * 24 * 60
    gain = (income.loc[36] / income.loc[27] - 1) * 100

    OUT.mkdir(parents=True, exist_ok=True)
    table.round(2).to_csv(OUT / "income.csv")

    axes = plt.figure(figsize=(7, 4.5)).gca()
    for clock in CLOCKS:
        axes.plot(income.index, income[clock], marker="o", label=clock)
    for count in (FIELDS, 2 * FIELDS, 3 * FIELDS):
        axes.axvline(count, color="grey", linewidth=0.5, linestyle=":")
    axes.set(xlabel="probes", ylabel="minerals, frames 2000-8000", title="E2: income against probe count")
    axes.legend()
    axes.figure.savefig(OUT / "income.png", dpi=150, bbox_inches="tight")

    print(f"matches used: {len(runs)}, with missed deliveries: {(runs['gathered'] != runs['gathered_expected']).sum()}")
    print(f"fewest minerals left in a field: {lowest_patch_left(runs)}")
    print(table.round(2).to_string())
    print("\ngain from 27 to 36 probes (percent)")
    print(gain.round(2).to_string())
    print(f"mean {gain.mean():.2f}, H2: {verdict(gain, thresholds())}")
    steps = table["mean"].diff() / table.index.to_series().diff()
    print("\nminerals added per extra probe since the level below")
    print(steps.round(1).to_string())


if __name__ == "__main__":
    main()
