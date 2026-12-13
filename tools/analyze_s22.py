"""S22: the second probe on a field is held short of it while the other one mines.

    uv run --project tools python tools/analyze_s22.py --commit <bot of S22> --s21 <bot of S21> [--experiment S23] [--also S25:<bot>]

docs/decisions/0036, also used for S23 to S33 (0037 to 0046). Reads data/raw/ only and writes to tools/out/s22/. The usual mining spot and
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


def field_idle(track):
    """Share of frames the field is mined, and frames it stands idle at each change of miner."""
    t = track[(track["frame"] >= 2000) & (track["frame"] < 8000)]
    frames = t[t["order"] == "MiningMinerals"]["frame"].drop_duplicates().sort_values().to_numpy()
    gaps = [b - a - 1 for a, b in zip(frames[:-1], frames[1:]) if b - a > 1]
    return len(frames) / (8000 - 2000) * 100, (sum(gaps) / len(gaps) if gaps else 0.0)


def cycle_frames(track):
    """Mean frames from one stint start on the field to the next: a stint plus the idle gap after it.

    Minerals per 6000 frames are 8 * 6000 / cycle, without the 8 mineral steps of the income
    (docs/decisions/0046).
    """
    t = track[(track["frame"] >= 2000) & (track["frame"] < 8000)].sort_values(["worker_id", "frame"])
    run = (t["order"] != t.groupby("worker_id")["order"].shift()).cumsum()
    starts = sorted(t[t["order"] == "MiningMinerals"].groupby(run)["frame"].min())
    starts = [s for s in starts if s > 2000]
    return (starts[-1] - starts[0]) / (len(starts) - 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran S22")
    parser.add_argument("--s21", required=True, help="git hash of the bot that ran S21")
    parser.add_argument("--experiment", default="S22", help="experiment to compare with S21")
    parser.add_argument("--also", action="append", default=[], help="more matches as EXPERIMENT:commit")
    args = parser.parse_args()
    out = REPO / "tools" / "out" / args.experiment.lower()
    out.mkdir(parents=True, exist_ok=True)

    s21 = {run["variant"]: (run, track) for run, track in matches("S21", args.s21)}
    one = stints(s21["one"][1])
    usual = one.groupby(["mine_x", "mine_y"]).size().idxmax()
    baseline = int(s21["two"][0]["gathered"] - s21["two"][0]["gathered_2000"])

    rows = []
    variants = [("two (S21)", *s21["two"])]
    for experiment, commit in [a.split(":") for a in args.also] + [(args.experiment, args.commit)]:
        variants += [(f"{run['variant']} ({experiment})", run, track) for run, track in matches(experiment, commit)]
    for name, run, track in variants:
        s = stints(track)
        shifted = ((s["mine_x"] != usual[0]) | (s["mine_y"] != usual[1])).mean() * 100
        stalled = (s["stall"] >= STALL_FRAMES).mean() * 100
        income = int(run["gathered"] - run["gathered_2000"])
        passed = shifted <= MAX_SHIFTED and stalled <= MAX_STALLED and income >= baseline
        busy, gap = field_idle(track)
        cycle = cycle_frames(track)
        rows.append(dict(variant=name, stints=len(s), shifted_percent=round(shifted, 1), stalled_percent=round(stalled, 1),
                         stint_median=mining_runs(track).median(), wait_mean=round(s["wait"].mean(), 1),
                         busy_percent=round(busy, 1), idle_per_change=round(gap, 1),
                         income=income, commands=int(run["commands"]), cycle_frames=round(cycle, 2),
                         rate=round(8 * 6000 / cycle, 1),
                         verdict="" if name.startswith("two") else ("passes" if passed else "fails")))
    table = pd.DataFrame(rows)
    table.to_csv(out / "summary.csv", index=False)
    print(f"usual spot {usual}, baseline income {baseline}")
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
