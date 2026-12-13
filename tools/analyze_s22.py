"""S22: the second probe on a field is held short of it while the other one mines.

    uv run --project tools python tools/analyze_s22.py --commit <bot of S22> --s21 <bot of S21> [--experiment S23]

docs/decisions/0036, also used for S23 (0037). Reads data/raw/ only and writes to tools/out/s22/. The usual mining spot and
the baseline come from S21 (docs/decisions/0035): "one" fixes the spot, "two" is the baseline.
"""

import argparse

import pandas as pd

from analyze_e0 import RAW, REPO
from analyze_s21 import STALL_FRAMES, stints

MAX_SHIFTED, MAX_STALLED = 20.0, 20.0


def matches(experiment, commit):
    for folder in sorted(RAW.iterdir()):
        if not (folder / "runs.csv").exists():
            continue
        run = pd.read_csv(folder / "runs.csv").iloc[0]
        if run["experiment"] == experiment and str(run["bot"]).split("+")[-1].startswith(commit) and run["complete"] == 1:
            yield run, pd.read_csv(folder / "track.csv")


def mining_runs(track):
    t = track[(track["frame"] >= 2000) & (track["frame"] < 8000)].sort_values(["worker_id", "frame"])
    run = (t["order"] != t.groupby("worker_id")["order"].shift()).cumsum()
    runs = t.groupby(["worker_id", run]).agg(order=("order", "first"), n=("frame", "size"))
    return runs[runs["order"] == "MiningMinerals"]["n"].iloc[1:-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran S22")
    parser.add_argument("--s21", required=True, help="git hash of the bot that ran S21")
    parser.add_argument("--experiment", default="S22", help="experiment to compare with S21")
    args = parser.parse_args()
    out = REPO / "tools" / "out" / args.experiment.lower()
    out.mkdir(parents=True, exist_ok=True)

    s21 = {run["variant"]: (run, track) for run, track in matches("S21", args.s21)}
    one = stints(s21["one"][1])
    usual = one.groupby(["mine_x", "mine_y"]).size().idxmax()
    baseline = int(s21["two"][0]["gathered"] - s21["two"][0]["gathered_2000"])

    rows = []
    variants = [("two (S21)", *s21["two"])] + [(run["variant"], run, track) for run, track in matches(args.experiment, args.commit)]
    for name, run, track in variants:
        s = stints(track)
        shifted = ((s["mine_x"] != usual[0]) | (s["mine_y"] != usual[1])).mean() * 100
        stalled = (s["stall"] >= STALL_FRAMES).mean() * 100
        income = int(run["gathered"] - run["gathered_2000"])
        passed = shifted <= MAX_SHIFTED and stalled <= MAX_STALLED and income >= baseline
        rows.append(dict(variant=name, stints=len(s), shifted_percent=round(shifted, 1), stalled_percent=round(stalled, 1),
                         stint_median=mining_runs(track).median(), wait_mean=round(s["wait"].mean(), 1),
                         income=income, commands=int(run["commands"]),
                         verdict="" if name.startswith("two") else ("passes" if passed else "fails")))
    table = pd.DataFrame(rows)
    table.to_csv(out / "summary.csv", index=False)
    print(f"usual spot {usual}, baseline income {baseline}")
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
