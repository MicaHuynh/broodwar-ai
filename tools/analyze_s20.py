"""S20: lock against the combo with slow fields first, 20 to 27 probes, over 60000 frames.

    uv run --project tools python tools/analyze_s20.py --commit <git hash of the bot>

docs/decisions/0034. Reads data/raw/ only and writes to tools/out/s20/. Income is the minerals
gathered from frame 2000 to 62000 divided by 10, in minerals per 6000 frames like the ceiling.
Thresholds come from experiments/s20-lock-<position>-20.json and were fixed before the run.
"""

import argparse
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from analyze_e0 import REPO
from analyze_s4 import load
from analyze_s10 import fewest_reaching

KINDS = ["lock", "slow"]
POSITIONS = ["2h", "5h", "7h", "10h"]
WINDOWS = 10


def thresholds(position):
    text = (REPO / "experiments" / f"s20-lock-{position}-20.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]


def verdict(found, better_by):
    if found["slow"] is None:
        return False
    if found["lock"] is None:
        return True
    return found["lock"] - found["slow"] >= better_by


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    args = parser.parse_args()
    out = REPO / "tools" / "out" / "s20"
    out.mkdir(parents=True, exist_ok=True)

    runs, _ = load(args.commit, "S20")
    runs = runs.assign(income=(runs["gathered"] - runs["gathered_2000"]) / WINDOWS,
                       kind=runs["variant"].str.split("-").str[0])
    print(f"matches used: {len(runs)}, incomplete: {(runs['complete'] != 1).sum()}, "
          f"with missed deliveries: {(runs['gathered'] != runs['gathered_expected']).sum()}")

    figure, axes = plt.subplots(1, 4, figsize=(19, 4.5), sharey=True)
    tables, reached = [], {}
    for axis, position in zip(axes, POSITIONS):
        limits = thresholds(position)
        floor = limits["ceiling"] * limits["reachPercent"] / 100
        table = runs[runs["start_clock"] == position].pivot(index="workers", columns="kind", values="income")[KINDS]
        for kind in KINDS:
            table[f"percent_{kind}"] = table[kind] / limits["ceiling"] * 100
        found = {kind: fewest_reaching(table[kind], floor) for kind in KINDS}
        better = verdict(found, limits["betterByProbes"])
        reached[position] = found["slow"] is not None and found["slow"] < 27
        print(f"\n=== {position}: ceiling {limits['ceiling']}, floor {floor:.1f}")
        print(table.round(1).to_string())
        print(f"fewest probes reaching the floor: {found}; slow {'better' if better else 'not better'}")
        tables.append(table.assign(position=position))
        for kind in KINDS:
            axis.plot(table.index, table[f"percent_{kind}"], marker="o", label=kind)
        axis.axhline(limits["reachPercent"], color="grey", linewidth=0.8, linestyle=":")
        axis.set(xlabel="probes", title=f"S20 {position}, 60000 frames")
    axes[0].set_ylabel("percent of the long ceiling")
    axes[0].legend()
    figure.savefig(out / "levels.png", dpi=150, bbox_inches="tight")
    pd.concat(tables).round(2).to_csv(out / "levels.csv")
    print(f"\nslow reaches the ceiling with fewer than 27 probes everywhere: {all(reached.values())} {reached}")


if __name__ == "__main__":
    main()
