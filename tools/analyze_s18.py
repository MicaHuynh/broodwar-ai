"""S18: lock against the combo with slow fields first, 18 to 27 probes at 2h, 7h and 10h.

    uv run --project tools python tools/analyze_s18.py --commit <git hash of the bot>

docs/decisions/0032. Reads data/raw/ only and writes to tools/out/s18/. Income is the minerals
gathered from frame 2000 to 8000. Thresholds come from experiments/s18-<kind>-<position>-18.json
and were fixed before the run. One match per setting.
"""

import argparse
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analyze_e0 import REPO
from analyze_s4 import load
from analyze_s10 import fewest_reaching

KINDS = ["lock", "slow"]


def thresholds(position):
    text = (REPO / "experiments" / f"s18-lock-{position}-18.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    args = parser.parse_args()
    out = REPO / "tools" / "out" / "s18"
    out.mkdir(parents=True, exist_ok=True)

    runs, _ = load(args.commit, "S18")
    runs = runs[~runs["variant"].str.startswith("track")]
    runs = runs.assign(income=runs["gathered"] - runs["gathered_2000"], kind=runs["variant"].str.split("-").str[0])
    print(f"matches used: {len(runs)}, with missed deliveries: {(runs['gathered'] != runs['gathered_expected']).sum()}")

    figure, axes = plt.subplots(1, 3, figsize=(15, 4.5), sharey=True)
    tables, better_everywhere = [], True
    for axis, position in zip(axes, ["2h", "7h", "10h"]):
        limits = thresholds(position)
        floor = limits["ceiling"] * limits["reachPercent"] / 100
        part = runs[runs["start_clock"] == position]
        table = part.pivot(index="workers", columns="kind", values="income")[KINDS]
        table["percent_of_ceiling_slow"] = table["slow"] / limits["ceiling"] * 100
        table["gain_percent"] = (table["slow"] / table["lock"] - 1) * 100
        found = {kind: fewest_reaching(table[kind], floor) for kind in KINDS}
        better = None not in found.values() and found["lock"] - found["slow"] >= limits["betterByProbes"]
        better_everywhere &= better
        print(f"\n=== {position}: ceiling {limits['ceiling']}, floor {floor:.0f}")
        print(table.round(1).to_string())
        print(f"fewest probes reaching the floor: {found}; slow {'better' if better else 'not better'}")
        tables.append(table.assign(position=position))
        for kind in KINDS:
            axis.plot(table.index, table[kind], marker="o", label=kind)
        axis.axhline(floor, color="grey", linewidth=0.8, linestyle=":")
        axis.set(xlabel="probes", title=f"S18 {position}")
    axes[0].set_ylabel("minerals, frames 2000-8000")
    axes[0].legend()
    figure.savefig(out / "levels.png", dpi=150, bbox_inches="tight")
    import pandas as pd

    pd.concat(tables).round(2).to_csv(out / "levels.csv")
    print(f"\nslow better at all three positions: {better_everywhere}")


if __name__ == "__main__":
    main()
