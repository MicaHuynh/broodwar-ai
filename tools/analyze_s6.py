"""S6: which via target gets fields 1, 3 and 6 round the stall at departure.

    uv run --project tools python tools/analyze_s6.py --commit <hash> [--combined-commit <hash>]

--commit ran the screening matches; --combined-commit ran the match that puts the best via of
each field together. Reads data/raw/ only and writes to tools/out/s6/. Thresholds come from
experiments/s6-lock.json and were fixed before the run. One match per setting.
"""

import argparse
import json
import re

import pandas as pd

from analyze_e0 import RAW, REPO
from analyze_s4 import load
from analyze_s5 import departures

OUT = REPO / "tools" / "out" / "s6"
BASELINE = "nine-lock"
CURRENT = "current"
COMBINED = "combined"
FIELDS = [1, 3, 6]
GEYSER = "via-gas"
SCREENED = [BASELINE, CURRENT] + [f"via-{k}" for k in range(1, 10)] + [GEYSER]


def thresholds():
    text = (REPO / "experiments" / "s6-lock.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]


def field_table(trips, moves):
    """Mean trip and mean frames to leave the Nexus, per variant and detoured field."""
    trip = trips.groupby(["variant", "rank"])["trip_frames"].mean().unstack()[FIELDS]
    leave = moves.groupby(["variant", "rank"])["leave"].mean().unstack()[FIELDS]
    return trip.add_prefix("trip_").join(leave.add_prefix("leave_"))


def best_vias(table, margin):
    """Per field: the screened via with the shortest trip, and whether it beats the current one."""
    rows = []
    for rank in FIELDS:
        # A field does not detour in the match whose via is the field itself.
        trips = table[f"trip_{rank}"].drop([BASELINE, CURRENT, f"via-{rank}", COMBINED], errors="ignore")
        best = trips.idxmin()
        current = table.loc[CURRENT, f"trip_{rank}"]
        rows.append((rank, best, trips[best], current, current - trips[best] >= margin))
    return pd.DataFrame(rows, columns=["rank", "best_via", "best_trip", "current_trip", "replace"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--combined-commit")
    args = parser.parse_args()

    runs, trips = load(args.commit, "S6")
    if args.combined_commit:
        more_runs, more_trips = load(args.combined_commit, "S6")
        runs = pd.concat([runs, more_runs[more_runs["variant"] == COMBINED]])
        trips = pd.concat([trips, more_trips[more_trips["variant"] == COMBINED]])

    order = [v for v in SCREENED + [COMBINED] if v in set(runs["variant"])]
    moves = pd.concat([departures(run) for run in runs.itertuples()])
    table = field_table(trips, moves).loc[order]
    minerals = runs.set_index("variant")["gathered"].loc[order]
    table.insert(0, "minerals", minerals)
    table.insert(1, "gain_over_current", ((minerals / minerals[CURRENT] - 1) * 100).round(2))

    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "variants.csv")
    limits = thresholds()
    best = best_vias(table, limits["betterViaFrames"])
    best.to_csv(OUT / "best.csv", index=False)

    print(f"matches used: {len(runs)}")
    print(table.round(1).to_string())
    print()
    print(best.round(1).to_string(index=False))
    if COMBINED in order:
        gain = table.loc[COMBINED, "gain_over_current"]
        print(f"\ncombined: {gain:+.2f}% over current, needs +{limits['keepGainPercent']}%")


if __name__ == "__main__":
    main()
