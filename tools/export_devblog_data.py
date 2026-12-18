"""Gathers the matches behind the mining posts into files that can be published.

    python tools/export_devblog_data.py [devblog-01|devblog-02]

Takes every match of the experiments a package covers, also failed and superseded ones, from data/raw/
and writes data/<package>/: matches.csv (runs.csv of every match), patches.csv and trips.csv.gz, and
track-<run>.csv.gz (every frame of every worker) for the few matches a figure is drawn from.
events.csv (every order of every worker, over 500 MB) stays out.
"""

import csv
import gzip
import io
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RAW = REPO / "data" / "raw"
PACKAGES = {  # experiments, and the matches whose per-frame track is published
    "devblog-01": ({"E0", "E1", "E2", "S19", "S20", "S60", "S61", "S62", "S63", "SHOT"}, []),
    # Post 5: the build-up of the CIG 2017 paper with SCV (S42-S59, docs/decisions/0056-0073).
    "devblog-02": ({f"S{n}" for n in range(42, 60)} | {"S58-try", "S59-try"},
                   ["20261215-004948-066", "20261215-005002-715"]),
}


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


def packed(path):
    """A gzip file whose bytes depend only on the data: mtime and file name are left out."""
    raw = open(path, "wb")
    return raw, gzip.GzipFile("", "wb", mtime=0, fileobj=raw)


def main():
    package = sys.argv[1] if len(sys.argv) > 1 else "devblog-01"
    experiments, tracks = PACKAGES[package]
    out = REPO / "data" / package
    out.mkdir(parents=True, exist_ok=True)
    matches, patches, trips = [], [], []
    for folder in sorted(RAW.iterdir()):
        runs = [run for run in rows(folder / "runs.csv") if run["experiment"] in experiments]
        if not runs:
            continue
        matches += runs
        patches += [{"run_id": folder.name, **row} for row in rows(folder / "patches.csv")]
        trips += [{"run_id": folder.name, **row} for row in rows(folder / "trips.csv")]
    for name, data in (("matches.csv", matches), ("patches.csv", patches)):
        with open(out / name, "w", newline="", encoding="utf-8") as file:
            write(file, data)
    raw, gz = packed(out / "trips.csv.gz")
    with raw, gz, io.TextIOWrapper(gz, encoding="utf-8", newline="") as file:
        write(file, trips)
    for run_id in tracks:
        raw, gz = packed(out / f"track-{run_id}.csv.gz")
        with raw, gz, open(RAW / run_id / "track.csv", "rb") as source:
            gz.write(source.read())
    print(f"{len(matches)} matches, {len(patches)} patch rows, {len(trips)} trips, {len(tracks)} tracks")


if __name__ == "__main__":
    main()
