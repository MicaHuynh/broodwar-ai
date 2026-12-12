"""S8: the 4 frame detour at every start position.

    uv run --project tools python tools/analyze_s8.py --commit <hash> [<hash> ...]

Reads data/raw/ only and writes to tools/out/s8/. Give every bot commit that ran S8 matches.
Thresholds come from experiments/s8-lock.json and were fixed before the run. One match per
setting and position.
"""

import argparse
import json
import re

import pandas as pd

from analyze_e0 import REPO
from analyze_s4 import load
from analyze_s5 import departures

OUT = REPO / "tools" / "out" / "s8"
CLOCKS = ["2h", "5h", "7h", "10h"]
BASELINE = "nine-lock"


def thresholds():
    text = (REPO / "experiments" / "s8-lock.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]


def read(commits):
    """Every S8 run of the given commits with the mean leave and trip frames per field."""
    runs, fields = [], []
    for commit in commits:
        found, trips = load(commit, "S8")
        for run in found.itertuples():
            # trips carries the variant only, so take this run's own trips by run id
            mine = trips[trips["run_id"] == run.run_id]
            table = pd.DataFrame({"leave": departures(run).groupby("rank")["leave"].mean(),
                                  "trip": mine.groupby("rank")["trip_frames"].mean()})
            table = table.rename_axis("rank").reset_index()
            fields.append(table.assign(clock=run.start_clock, variant=run.variant))
        runs.append(found)
    return pd.concat(runs), pd.concat(fields)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, nargs="+", help="git hashes of the bots that ran S8")
    runs, fields = read(parser.parse_args().commit)
    limits = thresholds()

    minerals = runs.pivot(index="start_clock", columns="variant", values="gathered").reindex(CLOCKS)
    gain = minerals.sub(minerals[BASELINE], axis=0).div(minerals[BASELINE], axis=0).mul(100)
    leave = fields.pivot_table(index="rank", columns=["clock", "variant"], values="leave")

    OUT.mkdir(parents=True, exist_ok=True)
    minerals.to_csv(OUT / "minerals.csv")
    fields.to_csv(OUT / "fields.csv", index=False)

    print(f"matches used: {len(runs)}")
    print(minerals.to_string())
    print("\ngain over lock only (percent)")
    print(gain.drop(columns=BASELINE).round(2).to_string())
    print("\nmean frames to leave the Nexus, lock only")
    lock = leave.xs(BASELINE, axis=1, level="variant")
    print(lock.round(1).to_string())
    print("\nstalling fields")
    for clock in lock.columns:
        stalls = lock.index[lock[clock] >= lock[clock].min() + limits["stallExtraFrames"]]
        print(f"  {clock}: {list(stalls)}")
    for variant in [c for c in minerals.columns if c != BASELINE]:
        print(f"\nmean frames to leave the Nexus, {variant}")
        print(leave.xs(variant, axis=1, level="variant").round(1).to_string())
        passed = list(gain.index[gain[variant] >= limits["keepGainPercent"]])
        print(f"positions where {variant} passes: {passed or 'none'}")


if __name__ == "__main__":
    main()
