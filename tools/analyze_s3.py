"""S3: does a detour ordered at delivery get round the stall on the field with distance rank 5?

    uv run --project tools python tools/analyze_s3.py --commit <git hash of the bot>

Compares one-probe matches: without detour (S2) and with each detour (S3). The threshold comes
from experiments/s3-via-field.json and was fixed before the run.
"""

import argparse
import json
import re

import numpy as np
import pandas as pd

from analyze_e0 import RAW, REPO, exclusion_reason

OUT = REPO / "tools" / "out" / "s3"
BASELINE = "single-probe-field5"


def threshold():
    text = (REPO / "experiments" / "s3-via-field.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]["keepTripFramesSaved"]


def path_after_delivery(track):
    """For every delivery: frames until the probe is nearer the field by 8 px, and until mining."""
    x, order = track["x"].to_numpy(), track["order"].to_numpy()
    carrying = track["carrying"].to_numpy()
    for start in np.flatnonzero((carrying[:-1] == 1) & (carrying[1:] == 0)) + 1:
        out = np.flatnonzero(x[start:] - x[start] >= 8)
        mining = np.flatnonzero(order[start:] == "MiningMinerals")
        if len(out) and len(mining):
            yield {"to_leave": int(out[0]), "to_mining": int(mining[0])}


def measure(commit):
    rows = []
    for folder in sorted(RAW.iterdir()):
        if not (folder / "runs.csv").exists() or not (folder / "track.csv").exists():
            continue
        run = pd.read_csv(folder / "runs.csv").iloc[0]
        if run["experiment"] not in ("S2", "S3") or exclusion_reason(run, commit):
            continue

        trips = pd.read_csv(folder / "trips.csv")
        path = pd.DataFrame(path_after_delivery(pd.read_csv(folder / "track.csv")))
        rows.append({
            "variant": run["variant"], "run_id": folder.name, "minerals": run["gathered"],
            "trips": len(trips), "trip_median": trips["trip_frames"].median(),
            "trip_mean": trips["trip_frames"].mean(), "to_leave": path["to_leave"].median(),
            "to_mining": path["to_mining"].median(), "retargets": trips["retargets"].sum(),
            "commands": run["commands"],
        })
    return pd.DataFrame(rows).set_index("variant")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    commit = parser.parse_args().commit

    table = measure(commit)
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "summary.csv")
    print(table.drop(columns="run_id").T.to_string())

    keep, base = threshold(), table.loc[BASELINE]
    print(f"\nverdict (median trip at least {keep} frames shorter, no fewer minerals):")
    for variant, row in table.drop(index=BASELINE).iterrows():
        saved = base["trip_median"] - row["trip_median"]
        works = saved >= keep and row["minerals"] >= base["minerals"]
        print(f"  {variant}: {'works' if works else 'does not work'} "
              f"(saves {saved:.0f} frames a trip, minerals {row['minerals'] - base['minerals']:+.0f})")


if __name__ == "__main__":
    main()
