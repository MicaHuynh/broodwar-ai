"""Recounts the main numbers of docs/devlog/03-bao-nhieu-probe.md from the published match files.

    python tools/verify_devblog_numbers.py
    python tools/verify_devblog_numbers.py --raw    # also against data/raw/, on the machine that ran the matches

Uses the Python standard library only and shares no code with the analysis scripts. Every match of the
tuned experiments is listed, also those that failed, so nothing can be left out quietly. Minerals are
counted two ways: by the game's own counter and as 8 per return trip. With --raw the counter in
events.csv is the third way, and the published files are compared with the originals. The date of the
commit that fixed the settings is compared with the start of each match.
"""

import argparse
import csv
import gzip
import statistics
import subprocess
from collections import defaultdict
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data" / "devblog-01"
RAW = REPO / "data" / "raw"
START, END = 2000, 62000
TUNED = ("S60", "S61", "S62", "S63")


def rows(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", newline="", encoding="utf-8") as file:
        yield from csv.DictReader(file)


def income(run):
    return (int(run["gathered"]) - int(run["gathered_2000"])) / (END - START) * 6000


def counted(trips):
    """A probe's first delivery has no trip row, and the game's counter starts at the 50 minerals a player begins with."""
    return 50 + 8 * (len(trips) + len({trip["worker_id"] for trip in trips}))


def settings_time(experiment):
    """When the last of the experiment's files was committed or changed."""
    paths = [path.relative_to(REPO).as_posix() for path in (REPO / "experiments").glob(f"{experiment.lower()}-*.json")]
    log = subprocess.run(["git", "log", "--format=%ad", "--date=format:%Y%m%d-%H%M%S", "--", *paths],
                         cwd=REPO, capture_output=True, text=True, check=True)
    return datetime.strptime(max(log.stdout.split()), "%Y%m%d-%H%M%S")


def check_raw(matches, trips):
    """The published rows against the files the bot wrote."""
    wrong = 0
    for run in matches:
        folder = RAW / run["run_id"]
        original = next(rows(folder / "runs.csv"))
        same = all(run[column] == value for column, value in original.items())
        same &= len(trips[run["run_id"]]) == sum(1 for _ in rows(folder / "trips.csv"))
        if run["experiment"] in TUNED:
            same &= max(int(row["gathered"]) for row in rows(folder / "events.csv")) == int(run["gathered"])
        if not same:
            wrong += 1
            print("  differs:", run["run_id"])
    print(f"\nAgainst data/raw/: {len(matches) - wrong} of {len(matches)} matches are the same")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", action="store_true", help="compare with data/raw/ too")
    args = parser.parse_args()

    matches = list(rows(DATA / "matches.csv"))
    trips = defaultdict(list)
    for trip in rows(DATA / "trips.csv.gz"):
        trips[trip["run_id"]].append(trip)

    def used(experiment, commit):
        return [run for run in matches if run["experiment"] == experiment and commit in run["bot"] and run["complete"] == "1"]

    ceilings = defaultdict(list)
    print("Ceiling: 36 locked probes (S19)")
    for run in matches:
        if run["experiment"] == "S19":
            print(f"  {run['run_id']} {run['start_clock']:>3} {income(run):7.1f}")
            ceilings[run["start_clock"]].append(income(run))
    ceilings = {clock: statistics.mean(values) for clock, values in ceilings.items()}

    print("\nEvery match with tuned paths")
    print(f"  {'run':22}{'exp':5}{'base':>5}{'probes':>7}{'counter':>9}{'trips':>8}{'% ceiling':>11}  settings committed before the match")
    for run in matches:
        if run["experiment"] not in TUNED:
            continue
        started = datetime.strptime(run["run_id"][:15], "%Y%m%d-%H%M%S")
        before = started > settings_time(run["experiment"])
        percent = 100 * income(run) / ceilings[run["start_clock"]]
        print(f"  {run['run_id']:22}{run['experiment']:5}{run['start_clock']:>5}{run['workers']:>7}{run['gathered']:>9}"
              f"{counted(trips[run['run_id']]):>8}{percent:>11.2f}  {'yes' if before else 'NO'}"
              f"{' DIRTY' if run['git_dirty'] != 'false' else ''}{'' if run['complete'] == '1' else ' INCOMPLETE'}")

    print("\nLocking only (S20), % of the ceiling by number of probes")
    for clock, ceiling in ceilings.items():
        levels = sorted((int(run["workers"]), round(100 * income(run) / ceiling, 1)) for run in used("S20", "2b31657")
                        if run["variant"].startswith("lock") and run["start_clock"] == clock)
        print(f"  {clock:>3}", "  ".join(f"{count}: {percent}" for count, percent in levels))

    print("\nIncome by number of probes (E2), frames 2000-8000")
    levels = defaultdict(list)
    for run in used("E2", "47ed3c8"):
        levels[int(run["workers"])].append(int(run["gathered"]) - int(run["gathered_2000"]))
    print("  " + "  ".join(f"{count}: {statistics.mean(levels[count]):.0f} (n={len(levels[count])})" for count in sorted(levels)))

    print("\nLocking against the game's default, from 4 to 18 probes (E1)")
    final = {(run["start_clock"], run["variant"]): int(run["gathered"]) for run in used("E1", "36a55fc")}
    gains = {clock: 100 * (final[clock, "lock"] / final[clock, "default"] - 1) for clock in ceilings}
    print("  gain:", "  ".join(f"{clock} {gain:+.1f}%" for clock, gain in gains.items()), f" mean {statistics.mean(gains.values()):+.1f}%")

    stints = [int(trip["mine_frames"]) for run in used("E0", "025f6ad") for trip in trips[run["run_id"]]]
    print(f"\nMining stint (E0): median {statistics.median(stints):.0f} frames over {len(stints)} trips")

    if args.raw:
        check_raw(matches, trips)


if __name__ == "__main__":
    main()
