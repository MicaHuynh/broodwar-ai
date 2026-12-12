"""S1: does the departure stall depend on the turn angle or on the obstacle the probe faces?

    uv run --project tools python tools/analyze_s1.py --commit <git hash of the bot>

Reads data/raw/ only and writes to tools/out/s1/. The threshold comes from
experiments/s1-stall.json and was fixed before the run.
"""

import argparse
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analyze_e0 import RAW, REPO, exclusion_reason

OUT = REPO / "tools" / "out" / "s1"
MOVED_PIXELS = 2


def threshold():
    text = (REPO / "experiments" / "s1-stall.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]["stallExtraFrames"]


def runs_of(commit):
    for folder in sorted(RAW.iterdir()):
        if (folder / "trials.csv").exists() and (folder / "runs.csv").exists():
            run = pd.read_csv(folder / "runs.csv").iloc[0]
            if run["experiment"] == "S1" and not exclusion_reason(run, commit):
                yield folder


def measure(folder):
    """Per trial: frames from the start of the move order until the probe is 2 px away."""
    trials = pd.read_csv(folder / "trials.csv")
    track = pd.read_csv(folder / "track.csv").drop_duplicates("frame").set_index("frame")
    rows = []
    for trial in trials.itertuples():
        after = track.loc[trial.command_frame + 1 : trial.command_frame + 48]
        ordered = after[after["order"] == "Move"]
        if ordered.empty:
            rows.append({"trial": trial.trial, "delay": np.nan, "never_ordered": True})
            continue
        begin = ordered.index[0]
        rest = track.loc[begin:after.index[-1]]
        away = rest[np.hypot(rest["x"] - trial.x, rest["y"] - trial.y) >= MOVED_PIXELS]
        rows.append({"trial": trial.trial, "delay": away.index[0] - begin if len(away) else np.nan,
                     "never_ordered": False})
    return trials.merge(pd.DataFrame(rows), on="trial").assign(run_id=folder.name)


def plot(table):
    figure, axes = plt.subplots(figsize=(8, 5))
    for setting, group in table.groupby("setting"):
        means = group.groupby(group["turn_deg"].abs())["delay"].mean()
        axes.plot(means.index, means.values, marker="o", label=setting)
    axes.set_xlabel("turn from the facing (degrees)")
    axes.set_ylabel("mean frames until 2 px away")
    axes.set_title("S1: delay after a move order")
    axes.legend(title="in front of the probe")
    figure.tight_layout()
    figure.savefig(OUT / "delay.png", dpi=150)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the trials")
    commit = parser.parse_args().commit

    table = pd.concat([measure(folder) for folder in runs_of(commit)], ignore_index=True)
    baseline = table[(table["setting"] == "open") & (table["turn_deg"] == 0)]["delay"].median()
    extra = threshold()
    table["turn"] = table["turn_deg"].abs()
    # A probe that never moved is counted apart, not as a stall.
    table["stall"] = np.where(table["delay"].notna(), table["delay"] - baseline >= extra, np.nan)

    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "trials.csv", index=False)
    plot(table)

    print(f"bot {commit}: {len(table)} trials, baseline {baseline:.0f} frames, stall from {baseline + extra:.0f}")
    print(f"never moved: {int(table['delay'].isna().sum())}")
    by = table.groupby(["turn", "setting"])
    print("\nmedian delay (frames)")
    print(by["delay"].median().unstack().to_string())
    print("\nstalled / moved")
    print(by["stall"].agg(lambda s: f"{int(s.sum())}/{int(s.count())}").unstack().to_string())


if __name__ == "__main__":
    main()
