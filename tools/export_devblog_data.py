"""Gathers the matches behind the first mining post into three files that can be published.

    python tools/export_devblog_data.py

Takes every match of the experiments the post uses, also failed and superseded ones, from data/raw/ and
writes data/devblog-01/: matches.csv (runs.csv of every match), patches.csv and trips.csv.gz.
events.csv (every order of every probe, over 500 MB) stays out.
"""

import csv
import gzip
import io
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RAW = REPO / "data" / "raw"
OUT = REPO / "data" / "devblog-01"
EXPERIMENTS = {"E0", "E1", "E2", "S19", "S20", "S60", "S61", "S62", "S63", "SHOT"}


def rows(path):
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def write(file, data):
    # Columns were only ever added at the end, so older files lack some of them.
    columns = list(dict.fromkeys(column for row in data for column in row))
    writer = csv.DictWriter(file, columns, restval="", lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    matches, patches, trips = [], [], []
    for folder in sorted(RAW.iterdir()):
        runs = [run for run in rows(folder / "runs.csv") if run["experiment"] in EXPERIMENTS]
        if not runs:
            continue
        matches += runs
        patches += [{"run_id": folder.name, **row} for row in rows(folder / "patches.csv")]
        trips += [{"run_id": folder.name, **row} for row in rows(folder / "trips.csv")]
    for name, data in (("matches.csv", matches), ("patches.csv", patches)):
        with open(OUT / name, "w", newline="", encoding="utf-8") as file:
            write(file, data)
    # mtime and file name are left out, so the same data always gives the same file.
    with open(OUT / "trips.csv.gz", "wb") as raw, gzip.GzipFile("", "wb", mtime=0, fileobj=raw) as packed:
        with io.TextIOWrapper(packed, encoding="utf-8", newline="") as file:
            write(file, trips)
    print(f"{len(matches)} matches, {len(patches)} patch rows, {len(trips)} trips")


if __name__ == "__main__":
    main()
