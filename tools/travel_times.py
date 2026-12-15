"""Collect the travel times the CIG 2017 queue needs before a match (docs/decisions/0072).

Averages per field come from the trips.csv of mineral-lock runs, times per starting position from the
travel.csv of earlier queue runs.

Usage: python tools/travel_times.py <output csv> --lock <run id>... [--queue <run id>...]
"""

import argparse
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
COLUMNS = ["dist_rank", "to_field", "x", "y", "frames"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path)
    parser.add_argument("--lock", nargs="+", required=True)
    parser.add_argument("--queue", nargs="*", default=[])
    args = parser.parse_args()

    trips = pd.concat(pd.read_csv(RAW / run / "trips.csv") for run in args.lock)
    means = trips.groupby("dist_rank")[["move_frames", "return_frames"]].mean().round().astype(int)
    rows = [(rank, 1, -1, -1, m.move_frames) for rank, m in means.iterrows()]
    if not args.queue:
        rows += [(rank, 0, -1, -1, m.return_frames) for rank, m in means.iterrows()]
    table = pd.DataFrame(rows, columns=COLUMNS)
    if args.queue:
        legs = pd.concat(pd.read_csv(RAW / run / "travel.csv") for run in args.queue)
        table = pd.concat([table, legs[COLUMNS]])
        missing = set(means.index) - set(legs[legs.to_field == 0].dist_rank)
        table = pd.concat([table, pd.DataFrame(
            [(r, 0, -1, -1, means.return_frames[r]) for r in missing], columns=COLUMNS)])
    table.to_csv(args.output, index=False, lineterminator="\n")
    print(means.to_string())
    print(f"{len(table)} rows in {args.output}")


if __name__ == "__main__":
    main()
