"""Variants over 18 to 27 probes at 5h: which one reaches the most with fewer probes.

    uv run --project tools python tools/analyze_s10.py --commit <git hash of the bot>
    uv run --project tools python tools/analyze_s10.py --commit <hash> --experiment S12 --kinds lock detour

S10 (docs/decisions/0023): the third probe goes to slow fields first, against nearest first.
S12 (docs/decisions/0026): every field detours, against lock only.
S15 (docs/decisions/0029): --experiment S15 --kinds lock resend both.

Reads data/raw/ only and writes to tools/out/<experiment>/. Income is the minerals gathered from
frame 2000 to 8000. Thresholds come from experiments/<experiment>-<first kind>-18.json and were
fixed before the run. One match per setting.
"""

import argparse
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analyze_e0 import REPO
from analyze_s4 import load


def thresholds(experiment, kind):
    text = (REPO / "experiments" / f"{experiment.lower()}-{kind}-18.json").read_text(encoding="utf-8")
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
    parser.add_argument("--experiment", default="S10")
    parser.add_argument("--kinds", nargs="+", default=["nearest", "slowest"], help="baseline first")
    args = parser.parse_args()
    kinds = args.kinds
    out = REPO / "tools" / "out" / args.experiment.lower()
    limits = thresholds(args.experiment, kinds[0])
    floor = limits["ceiling"] * limits["reachPercent"] / 100

    runs, trips = load(args.commit, args.experiment)
    runs = runs.assign(income=runs["gathered"] - runs["gathered_2000"], kind=runs["variant"].str.split("-").str[0])
    table = runs.pivot(index="workers", columns="kind", values="income")[kinds]
    for kind in kinds:
        table[f"percent_of_ceiling_{kind}"] = table[kind] / limits["ceiling"] * 100
    for kind in kinds[1:]:
        table[f"gain_percent_{kind}"] = (table[kind] / table[kinds[0]] - 1) * 100

    out.mkdir(parents=True, exist_ok=True)
    table.round(2).to_csv(out / "levels.csv")
    rates = field_rates(trips)
    rates.to_csv(out / "fields.csv")

    axes = plt.figure(figsize=(7, 4.5)).gca()
    for kind in kinds:
        axes.plot(table.index, table[kind], marker="o", label=kind)
    axes.axhline(floor, color="grey", linewidth=0.8, linestyle=":")
    axes.set(xlabel="probes", ylabel="minerals, frames 2000-8000", title=f"{args.experiment}: {', '.join(kinds)} (5h)")
    axes.legend()
    axes.figure.savefig(out / "levels.png", dpi=150, bbox_inches="tight")

    print(f"matches used: {len(runs)}, with missed deliveries: {(runs['gathered'] != runs['gathered_expected']).sum()}")
    print(f"floor: {floor:.0f}")
    print(table.round(1).to_string())
    found = {kind: fewest_reaching(table[kind], floor) for kind in kinds}
    print(f"\nfewest probes reaching the floor: {found}")
    for kind in kinds[1:]:
        print(f"mean gain of {kind}: {table[f'gain_percent_{kind}'].mean():.2f} percent")
        if found[kinds[0]] is not None and found[kind] is not None:
            better = found[kinds[0]] - found[kind] >= limits["betterByProbes"]
            print(f"{kind}: {'better' if better else 'not better'}")
    print("\nminerals per field, frames 2000-8000")
    print(rates.loc[[(k, n) for k in kinds for n in (18, 21, 24)]].to_string())


if __name__ == "__main__":
    main()
