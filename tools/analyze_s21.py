"""S21: does waiting for a busy field move the mining spot? One or two probes on field 2 at 5h.

    uv run --project tools python tools/analyze_s21.py --commit <git hash of the bot>

docs/decisions/0035. Reads data/raw/ only (track.csv) and writes to tools/out/s21/. A mining stint
is "shifted" when its position differs from the usual spot, the most common spot of the one-probe
match. A stint "waited" when the probe stood within NEAR_SPOT pixels of its mining spot for more
than WAIT_FRAMES frames before mining. A busy field does not show as WaitForMinerals: the probe
is pushed off (ResetCollision) and orders MoveToMinerals again until the field is free.
"""

import argparse

import pandas as pd

from analyze_e0 import RAW, REPO

WINDOW = (2000, 8000)
STALL_FRAMES = 10
# A lone probe always stands 5 frames at its spot before mining (S21 one), so waiting means more.
NEAR_SPOT, WAIT_FRAMES = 8, 8
CONFIRM_POINTS, REJECT_POINTS, MAX_SHIFT_ALONE, MIN_STINTS = 20, 5, 5, 20


def matches(commit):
    for folder in sorted(RAW.iterdir()):
        if not (folder / "runs.csv").exists():
            continue
        run = pd.read_csv(folder / "runs.csv").iloc[0]
        if run["experiment"] == "S21" and str(run["bot"]).split("+")[-1].startswith(commit) and run["complete"] == 1:
            yield run["variant"], pd.read_csv(folder / "track.csv")


def frames_near_spot(t, worker, start, x, y):
    """Frames the probe spent next to its mining spot before it started mining."""
    before = t[(t["worker_id"] == worker) & (t["frame"] < start)].tail(60)
    near = ((before["x"] - x) ** 2 + (before["y"] - y) ** 2) <= NEAR_SPOT ** 2
    count = 0
    for close in near.to_numpy()[::-1]:
        if not close:
            break
        count += 1
    return count


def stints(track):
    """One row per mining stint: its spot, the wait before it, the delivery after it and the stall."""
    t = track[(track["frame"] >= WINDOW[0]) & (track["frame"] < WINDOW[1])].sort_values(["worker_id", "frame"])
    t = t.reset_index(drop=True)
    moved = (t.groupby("worker_id")["x"].diff().fillna(1) != 0) | (t.groupby("worker_id")["y"].diff().fillna(1) != 0)
    t["moved"] = moved
    t["run"] = (t["order"] != t.groupby("worker_id")["order"].shift()).cumsum()
    runs = t.groupby(["worker_id", "run"]).agg(order=("order", "first"), n=("frame", "size"), x=("x", "last"),
                                                 y=("y", "last"), first=("frame", "first"),
                                                 angle=("angle", "last")).reset_index()
    rows = []
    for worker, g in runs.groupby("worker_id"):
        g = g.reset_index(drop=True)
        for i in range(1, len(g) - 3):
            if g.at[i, "order"] != "MiningMinerals":
                continue
            wait = frames_near_spot(t, worker, g.at[i, "first"], g.at[i, "x"], g.at[i, "y"])
            j = i + 1
            while j < len(g) and g.at[j, "order"] != "ReturnMinerals":
                j += 1
            if j + 1 >= len(g) or g.at[j + 1, "order"] != "MoveToMinerals":
                continue
            leg = t[(t["worker_id"] == worker) & (t["frame"] >= g.at[j + 1, "first"])].head(40)["moved"].to_numpy()
            stall = next((k for k, m in enumerate(leg) if m), len(leg))
            rows.append(dict(worker=worker, mine_x=g.at[i, "x"], mine_y=g.at[i, "y"], wait=wait,
                             deliver_y=g.at[j, "y"], deliver_angle=round(g.at[j, "angle"], 2), stall=stall))
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    args = parser.parse_args()
    out = REPO / "tools" / "out" / "s21"
    out.mkdir(parents=True, exist_ok=True)

    data = {variant: stints(track) for variant, track in matches(args.commit)}
    one = data["one"]
    usual = one.groupby(["mine_x", "mine_y"]).size().idxmax()
    summary = []
    for variant, s in data.items():
        s = s.assign(shifted=(s["mine_x"] != usual[0]) | (s["mine_y"] != usual[1]), waited=s["wait"] > WAIT_FRAMES,
                     stalled=s["stall"] >= STALL_FRAMES, variant=variant)
        s.to_csv(out / f"stints-{variant}.csv", index=False)
        for waited, part in s.groupby("waited"):
            summary.append(dict(variant=variant, waited=waited, stints=len(part),
                                shifted_percent=round(part["shifted"].mean() * 100, 1),
                                stalled_percent=round(part["stalled"].mean() * 100, 1)))
        print(f"\n=== {variant}: spots (x, y) -> stints, stalled share")
        print(s.groupby(["mine_x", "mine_y", "deliver_y"]).agg(n=("stall", "size"), stalled=("stalled", "mean"))
              .round(2).to_string())
    table = pd.DataFrame(summary)
    table.to_csv(out / "summary.csv", index=False)
    print(f"\nusual spot: {usual}")
    print(table.to_string(index=False))

    alone = table[table["variant"] == "one"]["shifted_percent"].max()
    two = table[table["variant"] == "two"].set_index("waited")
    after_wait = two.at[True, "shifted_percent"] if True in two.index else float("nan")
    if False in two.index and two.at[False, "stints"] >= MIN_STINTS:
        base, against = two.at[False, "shifted_percent"], "two without waiting"
    else:
        base, against = alone, "one probe"
    gap = after_wait - base
    print(f"\none probe shifted: {alone} percent (stable spot: {alone <= MAX_SHIFT_ALONE})")
    print(f"after waiting {after_wait} percent against {against} {base} percent: gap {gap:.1f} points")
    verdict = "confirmed" if gap >= CONFIRM_POINTS else "rejected" if gap < REJECT_POINTS else "not enough data"
    print(f"H-C: {verdict}")


if __name__ == "__main__":
    main()
