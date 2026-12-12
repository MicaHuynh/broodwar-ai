"""E5 pilot: do extra commands at delivery or pickup bring in more minerals?

    uv run --project tools python tools/analyze_e5.py --commit <git hash of the bot>

Reads data/raw/ only and writes to tools/out/e5/. The threshold comes from
experiments/e5-lock.json. The game is nearly deterministic and there are two matches per
start position, so no confidence interval is given.
"""

import argparse
import json
import re

from analyze_e0 import REPO, load
from analyze_e0_track import SEGMENTS, split_all

OUT = REPO / "tools" / "out" / "e5"
BASELINE = "lock-lab"


def threshold():
    text = (REPO / "experiments" / "e5-lock.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]["keepGainPercent"]


def gains(used):
    """Mean minerals per variant and start position, and the gain over the baseline in percent."""
    minerals = used.groupby(["variant", "start_clock"])["gathered"].mean().unstack("start_clock")
    percent = (minerals / minerals.loc[BASELINE] - 1) * 100
    return minerals, percent


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the batch")
    commit = parser.parse_args().commit

    runs, trips = load(commit, "E5")
    used = runs[runs["excluded"] == ""]
    minerals, percent = gains(used)

    split = split_all(runs, trips)
    variant_of = dict(zip(used["run_id"], used["variant"]))
    split["variant"] = split["run_id"].map(variant_of)
    segments = split.groupby("variant")[SEGMENTS + ["trip_frames"]].mean()
    commands = used.groupby("variant")["commands"].mean()

    OUT.mkdir(parents=True, exist_ok=True)
    minerals.to_csv(OUT / "minerals.csv")
    segments.to_csv(OUT / "segments.csv")

    keep = threshold()
    print(f"bot {commit}: {len(used)} matches used, {len(runs) - len(used)} excluded "
          f"{runs[runs['excluded'] != '']['excluded'].value_counts().to_dict()}")
    print("\nminerals at the last frame (mean per start position)")
    print(minerals.round(0).to_string())
    print("\ngain over the baseline, percent")
    print(percent.assign(mean=percent.mean(axis=1)).round(2).to_string())
    print("\nmean frames per trip")
    print(segments.T.round(1).to_string())
    print("\ncommands per match:", commands.round(0).to_dict())
    print(f"\nverdict (keep if mean gain >= {keep}% and no start position below the baseline):")
    for variant in percent.index.drop(BASELINE):
        row = percent.loc[variant]
        verdict = "worth a full E5 test" if row.mean() >= keep and row.min() >= 0 else "not worth it"
        print(f"  {variant}: {verdict} (mean {row.mean():+.2f}%, worst {row.min():+.2f}%)")


if __name__ == "__main__":
    main()
