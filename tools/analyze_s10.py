"""S10: the third probe of a field goes to the slow fields first, against nearest first, at 5h.

    uv run --project tools python tools/analyze_s10.py --commit <git hash of the bot>

Reads data/raw/ only and writes to tools/out/s10/. Income is the minerals gathered from frame
2000 to 8000. Thresholds come from experiments/s10-nearest-18.json and were fixed before the run
(docs/decisions/0023). One match per setting.
"""

import argparse
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analyze_e0 import REPO
from analyze_s4 import load

OUT = REPO / "tools" / "out" / "s10"
KINDS = ["nearest", "slowest"]


def thresholds():
    text = (REPO / "experiments" / "s10-nearest-18.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]


def fewest_reaching(income, floor):
    """Smallest probe count from which every level reaches the floor, or None."""
    reached = None
    for count in sorted(income.index, reverse=True):
        if income[count] < floor:
            break
        reached = count
    return reached


def field_rates(trips):
    """Minerals per field in the window, by probe count and order."""
    window = trips[(trips["end_frame"] > 2000) & (trips["end_frame"] <= 8000)]
    window = window.assign(kind=window["variant"].str.split("-").str[0],
                           workers=window["variant"].str.split("-").str[1].astype(int))
    return (window.groupby(["kind", "workers", "rank"]).size() * 8).unstack("rank")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    commit = parser.parse_args().commit
    limits = thresholds()
    floor = limits["ceiling"] * limits["reachPercent"] / 100

    runs, trips = load(commit, "S10")
    runs = runs.assign(income=runs["gathered"] - runs["gathered_2000"], kind=runs["variant"].str.split("-").str[0])
    table = runs.pivot(index="workers", columns="kind", values="income")[KINDS]
    table["percent_of_ceiling_nearest"] = table["nearest"] / limits["ceiling"] * 100
    table["percent_of_ceiling_slowest"] = table["slowest"] / limits["ceiling"] * 100

    OUT.mkdir(parents=True, exist_ok=True)
    table.round(2).to_csv(OUT / "levels.csv")
    rates = field_rates(trips)
    rates.to_csv(OUT / "fields.csv")

    axes = plt.figure(figsize=(7, 4.5)).gca()
    for kind in KINDS:
        axes.plot(table.index, table[kind], marker="o", label=kind)
    axes.axhline(floor, color="grey", linewidth=0.8, linestyle=":")
    axes.set(xlabel="probes", ylabel="minerals, frames 2000-8000", title="S10: third probe, nearest or slowest field first (5h)")
    axes.legend()
    axes.figure.savefig(OUT / "levels.png", dpi=150, bbox_inches="tight")

    print(f"matches used: {len(runs)}, with missed deliveries: {(runs['gathered'] != runs['gathered_expected']).sum()}")
    print(f"floor: {floor:.0f}")
    print(table.round(1).to_string())
    found = {kind: fewest_reaching(table[kind], floor) for kind in KINDS}
    print(f"\nfewest probes reaching the floor: {found}")
    if None not in found.values():
        better = found["nearest"] - found["slowest"] >= limits["betterByProbes"]
        print(f"slowest first: {'better' if better else 'not better'}")
    print("\nminerals per field, frames 2000-8000")
    print(rates.loc[[(k, n) for k in KINDS for n in (18, 21, 24)]].to_string())


if __name__ == "__main__":
    main()
