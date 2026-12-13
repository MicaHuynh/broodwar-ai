"""S28: the field hold of S26 with 18 to 24 probes at 5h, over 60000 frames, against S20.

    uv run --project tools python tools/analyze_s28.py --commit <bot of S28> --s20 <bot of S20> [--experiment S29 --kinds sel13,sel26]

docs/decisions/0042, also used for S29 (0043). Reads data/raw/ only and writes to
tools/out/<experiment>/. Income is the minerals
gathered from frame 2000 to 62000 divided by 10, in minerals per 6000 frames like the ceiling.
Thresholds come from the first config of the experiment and were fixed before the run.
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

WINDOWS = 10


def thresholds(experiment, kind):
    path = sorted((REPO / "experiments").glob(f"{experiment.lower()}-{kind}-*.json"))[0]
    text = path.read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]


def incomes(commit, experiment, kinds):
    runs, _ = load(commit, experiment)
    runs = runs[runs["start_clock"] == "5h"]
    runs = runs.assign(income=(runs["gathered"] - runs["gathered_2000"]) / WINDOWS,
                       kind=runs["variant"].str.split("-").str[0])
    runs = runs[runs["kind"].isin(kinds)]
    print(f"{experiment}: matches used {len(runs)}")
    return runs.pivot(index="workers", columns="kind", values="income")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran S28")
    parser.add_argument("--s20", required=True, help="git hash of the bot that ran S20")
    parser.add_argument("--experiment", default="S28")
    parser.add_argument("--kinds", default="hold,holddet", help="variant prefixes, comma separated")
    args = parser.parse_args()
    kinds = args.kinds.split(",")
    out = REPO / "tools" / "out" / args.experiment.lower()
    out.mkdir(parents=True, exist_ok=True)

    limits = thresholds(args.experiment, kinds[0])
    floor = limits["ceiling"] * limits["reachPercent"] / 100
    s20 = incomes(args.s20, "S20", ["slow"]).rename(columns={"slow": "s20"})
    table = incomes(args.commit, args.experiment, kinds).join(s20, how="outer")[["s20"] + kinds]
    for kind in ["s20"] + kinds:
        table[f"percent_{kind}"] = table[kind] / limits["ceiling"] * 100
    print(f"ceiling {limits['ceiling']}, floor {floor:.1f}")
    print(table.round(1).to_string())

    for kind in kinds:
        found = fewest_reaching(table[kind].dropna(), floor)
        better = found is not None and limits["s20Probes"] - found >= limits["betterByProbes"]
        print(f"{kind}: fewest probes reaching the floor {found}; "
              f"{'better than' if better else 'not better than'} S20 ({limits['s20Probes']})")

    figure, axis = plt.subplots(figsize=(7, 4.5))
    for kind in ["s20"] + kinds:
        series = table[f"percent_{kind}"].dropna()
        axis.plot(series.index, series, marker="o", label=kind)
    axis.axhline(limits["reachPercent"], color="grey", linewidth=0.8, linestyle=":")
    axis.set(xlabel="probes", ylabel="percent of the long ceiling", title=f"{args.experiment} at 5h, 60000 frames")
    axis.legend()
    figure.savefig(out / "levels.png", dpi=150, bbox_inches="tight")
    table.round(2).to_csv(out / "levels.csv")


if __name__ == "__main__":
    main()
