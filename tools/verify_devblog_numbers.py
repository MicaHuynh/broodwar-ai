"""Recounts the main numbers of docs/devlog/03-bao-nhieu-probe.md straight from the raw match files.

    python tools/verify_devblog_numbers.py

Uses the Python standard library only and shares no code with the other scripts. Every match of the
experiments is listed, also those that failed, so nothing can be left out quietly. Minerals are counted
three ways: the game's own counter in runs.csv, the same counter in events.csv, and 8 per return trip
in trips.csv. The date of the commit with the prediction is compared with the start of each match.
"""

import csv
import statistics
import subprocess
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RAW = REPO / "data" / "raw"
START, END = 2000, 62000
# experiment: the decision note that holds the prediction
TUNED = {"S60": "0075", "S61": "0076", "S62": "0077", "S63": "0078"}


def rows(path):
    with open(path, newline="", encoding="utf-8") as file:
        yield from csv.DictReader(file)


def matches():
    for folder in sorted(RAW.iterdir()):
        path = folder / "runs.csv"
        if path.exists():
            for run in rows(path):
                yield folder, run


def income(run):
    return (int(run["gathered"]) - int(run["gathered_2000"])) / (END - START) * 6000


def last_in_events(folder):
    return max(int(row["gathered"]) for row in rows(folder / "events.csv"))


def from_trips(folder):
    """A probe's first delivery has no trip row, and the game's counter starts at the 50 minerals a player begins with."""
    trips = list(rows(folder / "trips.csv"))
    return 50 + 8 * (len(trips) + len({trip["worker_id"] for trip in trips}))


def prediction_time(note):
    path = next((REPO / "docs" / "decisions").glob(f"{note}-*.md")).relative_to(REPO).as_posix()
    log = subprocess.run(["git", "log", "--format=%ad", "--date=format:%Y%m%d-%H%M%S", "--", path],
                         cwd=REPO, capture_output=True, text=True, check=True)
    return log.stdout.split()[-1]


def main():
    every = list(matches())
    print(len(every), "matches in data/raw\n")

    ceilings = {}
    print("Ceiling: matches with 36 locked probes")
    for folder, run in every:
        if run["workers"] == "36" and run["frames"] == str(END) and run["complete"] == "1":
            print(f"  {folder.name} {run['experiment']:4} {run['variant']:16} {run['start_clock']:>3} {income(run):7.1f}")
            if run["variant"].startswith("ceiling"):
                ceilings.setdefault(run["start_clock"], []).append(income(run))
    ceilings = {clock: statistics.mean(values) for clock, values in ceilings.items()}
    print("  used:", {clock: round(value, 1) for clock, value in ceilings.items()})

    print("\nEvery match of the tuned experiments")
    print(f"  {'run':22}{'exp':5}{'base':>5}{'probes':>7}{'runs.csv':>10}{'events':>8}{'trips':>8}{'% ceiling':>11}  predicted before the match")
    for folder, run in every:
        if run["experiment"] not in TUNED:
            continue
        noted = prediction_time(TUNED[run["experiment"]])
        started = folder.name[:15]
        wait = datetime.strptime(started, "%Y%m%d-%H%M%S") - datetime.strptime(noted, "%Y%m%d-%H%M%S")
        percent = 100 * income(run) / ceilings[run["start_clock"]]
        print(f"  {folder.name:22}{run['experiment']:5}{run['start_clock']:>5}{run['workers']:>7}{run['gathered']:>10}"
              f"{last_in_events(folder):>8}{from_trips(folder):>8}{percent:>11.2f}  "
              f"{'yes' if wait.total_seconds() > 0 else 'NO'}, {wait.total_seconds() / 60:.0f} min; bot {run['bot'][6:13]}"
              f"{' DIRTY' if run['git_dirty'] != 'false' else ''}{'' if run['complete'] == '1' else ' INCOMPLETE'}")

    print("\nLocking only (S20), % of the ceiling by number of probes")
    for clock, ceiling in ceilings.items():
        levels = sorted((int(run["workers"]), round(100 * income(run) / ceiling, 1)) for _, run in every
                        if run["experiment"] == "S20" and run["variant"].startswith("lock")
                        and run["start_clock"] == clock and run["complete"] == "1" and "2b31657" in run["bot"])
        print(f"  {clock:>3}", "  ".join(f"{count}: {percent}" for count, percent in levels))

    print("\nIncome by number of probes (E2), frames 2000-8000")
    levels = {}
    for _, run in every:
        if run["experiment"] == "E2" and "47ed3c8" in run["bot"] and run["complete"] == "1":
            levels.setdefault(int(run["workers"]), []).append(int(run["gathered"]) - int(run["gathered_2000"]))
    print("  " + "  ".join(f"{count}: {statistics.mean(levels[count]):.0f} (n={len(levels[count])})" for count in sorted(levels)))

    print("\nLocking against the game's default, from 4 to 18 probes (E1)")
    for _, run in every:
        if run["experiment"] == "E1" and "36a55fc" in run["bot"] and run["complete"] == "1":
            print(f"  {run['start_clock']:>3} {run['variant']:16} {run['gathered']}")

    stints = [int(trip["mine_frames"]) for folder, run in every
              if run["experiment"] == "E0" and "025f6ad" in run["bot"] and run["complete"] == "1"
              for trip in rows(folder / "trips.csv")]
    print(f"\nMining stint (E0): median {statistics.median(stints)} frames over {len(stints)} trips")


if __name__ == "__main__":
    main()
