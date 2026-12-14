"""S42: the Terran build-up of Rooijackers and Winands (CIG 2017) on Astral Balance at 2h.

    uv run --project tools python tools/analyze_s42.py --commit <bot of S42> [--experiment S42]

docs/decisions/0056. Reads data/raw/ only and writes to tools/out/<experiment>/. Minerals at
frames 2000, 4000 and 8000 come from runs.csv (gatheredMinerals). trips.csv leaves out each
worker's first trip, so 8 per trip falls short by a growing amount (114 at frame 2000 in S42);
it is written to by_thousand.csv for the shape only and not compared with the paper.
"""

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analyze_e0 import REPO
from analyze_s4 import load

FRAMES = list(range(1000, 9000, 1000))
MINERALS_PER_TRIP = 8
PAPER = {
    "builtin": [250, 570, 1010, 1550, 2158, 2776, 3398, 4016],
    "lock": [250, 594, 1066, 1687, 2408, 3131, 3860, 4571],
    "paper best (co-op path + queue)": [255, 597, 1090, 1710, 2431, 3180, 3931, 4678],
}
MATCH_PERCENT = 3.0
GAIN_PERCENT = 7.0
SEED = 42


def bootstrap_ci(values, rng, rounds=10000):
    means = rng.choice(values, size=(rounds, len(values)), replace=True).mean(axis=1)
    return np.percentile(means, [2.5, 97.5])


def by_thousand(runs, trips):
    rows = []
    for run_id, run in runs.set_index("run_id").iterrows():
        ends = trips.loc[trips["run_id"] == run_id, "end_frame"]
        row = {"run_id": run_id, "variant": run["variant"]}
        row.update({f: MINERALS_PER_TRIP * int((ends <= f).sum()) for f in FRAMES})
        row.update({"runs_2000": run["gathered_2000"], "runs_4000": run["gathered_4000"], "runs_8000": run["gathered"]})
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    parser.add_argument("--experiment", default="S42")
    args = parser.parse_args()

    runs, trips = load(args.commit, args.experiment)
    table = by_thousand(runs, trips)
    out = REPO / "tools" / "out" / args.experiment.lower()
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "by_thousand.csv", index=False)

    rng = np.random.default_rng(SEED)
    points = [2000, 4000, 8000]
    means = table.groupby("variant")[[f"runs_{f}" for f in points]].mean().round(0)
    means.columns = points
    print("Mean minerals gathered (runs.csv):")
    print(means.to_string())

    print("\nFrame 8000 from runs.csv (gatheredMinerals):")
    finals = {}
    for variant, group in table.groupby("variant"):
        values = group["runs_8000"].to_numpy(dtype=float)
        low, high = bootstrap_ci(values, rng)
        finals[variant] = values.mean()
        line = f"  {variant}: n {len(values)}, mean {values.mean():.0f}, sd {values.std(ddof=1):.0f}, 95% CI {low:.0f}-{high:.0f}"
        if variant in PAPER:
            paper = PAPER[variant][-1]
            off = 100 * (values.mean() - paper) / paper
            verdict = "matches" if abs(off) <= MATCH_PERCENT else "does not match"
            line += f", paper {paper}, off {off:+.1f}% -> {verdict} (limit {MATCH_PERCENT}%)"
        print(line)
    if {"builtin", "lock"} <= finals.keys():
        gain = 100 * (finals["lock"] / finals["builtin"] - 1)
        verdict = "same direction" if gain >= GAIN_PERCENT else "too small"
        print(f"  lock over builtin: {gain:+.1f}% (paper +13.8%, needs at least {GAIN_PERCENT}%) -> {verdict}")

    fig, ax = plt.subplots(figsize=(7, 4))
    for variant, row in means.iterrows():
        ax.plot(points, row.values, marker="o", linestyle="none", label=f"ours: {variant}")
    for name, values in PAPER.items():
        ax.plot(FRAMES, values, linestyle="--", label=f"paper: {name}")
    ax.set_xlabel("frame")
    ax.set_ylabel("minerals gathered")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "by_thousand.png", dpi=120)
    pd.DataFrame(PAPER, index=FRAMES).to_csv(out / "paper_table1.csv")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
