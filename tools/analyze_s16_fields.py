import sys

import pandas as pd

RAW = r"C:\Project\Broodwar AI\data\raw"


def load(run):
    t = pd.read_csv(f"{RAW}\\{run}\\track.csv")
    ranks = pd.read_csv(f"{RAW}\\{run}\\patches.csv").set_index("patch_id")["dist_rank"]
    t = t[(t.frame >= 2000) & (t.frame < 8000)].sort_values(["worker_id", "frame"]).reset_index(drop=True)
    t["run"] = (t.order != t.groupby("worker_id").order.shift()).cumsum()
    return t, ranks


def stints(t):
    runs = t.groupby(["patch_id", "worker_id", "run"]).agg(
        order=("order", "first"), start=("frame", "first"), end=("frame", "last")).reset_index()
    runs["frames"] = runs.end - runs.start + 1
    return runs


def per_field(t, ranks):
    runs = stints(t)
    rows = []
    for patch, part in runs.groupby("patch_id"):
        mines = part[part.order == "MiningMinerals"].sort_values("start").reset_index(drop=True)
        inner = mines[(mines.start > 2000) & (mines.end < 7999)]
        # Away: from the end of a probe's stint to its next arrival (first Wait or Mining frame).
        away, wait = [], []
        for w, wm in part.sort_values("start").groupby("worker_id"):
            wm = wm.reset_index(drop=True)
            for i in range(len(wm) - 1):
                if wm.order[i] != "MiningMinerals":
                    continue
                j = i + 1
                while j < len(wm) and wm.order[j] not in ("WaitForMinerals", "MiningMinerals"):
                    j += 1
                if j >= len(wm):
                    continue
                away.append(wm.start[j] - wm.end[i] - 1)
                k = j
                wait.append(wm.frames[j] if wm.order[j] == "WaitForMinerals" else 0)
        gaps = []
        for i in range(1, len(mines)):
            gaps.append(mines.start[i] - mines.end[i - 1] - 1)
        g = pd.Series(gaps)
        a = pd.Series(away)
        rows.append(dict(rank=ranks[patch], workers=part.worker_id.nunique(),
                         busy=round(mines.frames.sum() / 60, 1), stint=round(inner.frames.mean(), 1),
                         away=round(a.mean(), 1), away_sd=round(a.std(), 1),
                         away_over_stint=round((a > inner.frames.mean()).mean() * 100),
                         wait=round(pd.Series(wait).mean(), 1),
                         idle=int(g.clip(lower=0).sum()), late=int((g > 0).sum()), handoffs=len(g)))
    return pd.DataFrame(rows).sort_values("rank").set_index("rank")


for run in sys.argv[1:]:
    t, ranks = load(run)
    f = per_field(t, ranks)
    print(f"\n=== {run}")
    print(f.to_string())
    two = f[f.workers == 2]
    print("two-probe fields: busy", round(two.busy.mean(), 1), "stint", round(two.stint.mean(), 1),
          "away", round(two.away.mean(), 1), "idle", int(two.idle.sum()), "late", int(two.late.sum()),
          "of", int(two.handoffs.sum()))
