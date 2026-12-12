"""S4: with nine probes, do detours for the stalling fields bring in more minerals?

    uv run --project tools python tools/analyze_s4.py --commit <git hash of the bot>

Reads data/raw/ only and writes to tools/out/s4/. The threshold comes from
experiments/s4-detour.json and was fixed before the run.
"""

import argparse
import json
import re

import pandas as pd

from analyze_e0 import RAW, REPO, exclusion_reason

OUT = REPO / "tools" / "out" / "s4"
BASELINE = "nine-lock"


def settings():
    text = (REPO / "experiments" / "s4-detour.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))


def load(commit, experiment="S4"):
    runs, trips = [], []
    for folder in sorted(RAW.iterdir()):
        if not (folder / "runs.csv").exists():
            continue
        run = pd.read_csv(folder / "runs.csv").iloc[0]
        if run["experiment"] != experiment or exclusion_reason(run, commit):
            continue
        runs.append(run)
        ranks = pd.read_csv(folder / "patches.csv")[["tile_x", "tile_y", "dist_rank"]]
        ranks.columns = ["patch_tile_x", "patch_tile_y", "rank"]
        trips.append(pd.read_csv(folder / "trips.csv").merge(ranks).assign(variant=run["variant"]))
    return pd.DataFrame(runs), pd.concat(trips, ignore_index=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    commit = parser.parse_args().commit

    config = settings()
    runs, trips = load(commit)
    minerals = runs.groupby("variant")["gathered"].agg(["mean", "min", "max", "size"])
    fields = trips.groupby(["rank", "variant"])["trip_frames"].median().unstack()
    fields["saved"] = fields[BASELINE] - fields["nine-detour"]
    fields["via"] = [config["detour"]["viaByRank"].get(str(rank), "") for rank in fields.index]

    OUT.mkdir(parents=True, exist_ok=True)
    minerals.to_csv(OUT / "minerals.csv")
    fields.to_csv(OUT / "fields.csv")
    print("minerals at the last frame")
    print(minerals.to_string())
    print("\nmedian trip per field (frames), by distance rank")
    print(fields.to_string())

    gain = (minerals.loc["nine-detour", "mean"] / minerals.loc[BASELINE, "mean"] - 1) * 100
    keep = config["thresholds"]["keepGainPercent"]
    print(f"\nverdict: {'works' if gain >= keep else 'does not work'} (gain {gain:+.2f}%, needs {keep}%)")


if __name__ == "__main__":
    main()
