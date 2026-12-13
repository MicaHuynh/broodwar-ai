import sys

import pandas as pd

RAW = r"C:\Project\Broodwar AI\data\raw"


def phases(run):
    t = pd.read_csv(f"{RAW}\\{run}\\track.csv")
    ranks = pd.read_csv(f"{RAW}\\{run}\\patches.csv").set_index("patch_id")["dist_rank"]
    t = t[(t.frame >= 2000) & (t.frame < 8000)].sort_values(["worker_id", "frame"]).reset_index(drop=True)
    moved = (t.groupby("worker_id").x.diff().fillna(1) != 0) | (t.groupby("worker_id").y.diff().fillna(1) != 0)
    t["phase"] = t.order
    t.loc[(t.order == "MoveToMinerals") & ~moved, "phase"] = "MoveStill"
    t.loc[(t.order == "ReturnMinerals") & ~moved, "phase"] = "ReturnStill"
    # Trip id: a new trip starts at each MiningMinerals run start.
    start = (t.order == "MiningMinerals") & (t.groupby("worker_id").order.shift() != "MiningMinerals")
    t["trip"] = start.groupby(t.worker_id).cumsum()
    t = t[t.trip > 0]
    counts = t.groupby(["worker_id", "trip", "phase"]).size().unstack(fill_value=0)
    first = t.groupby(["worker_id", "trip"]).patch_id.first()
    counts["rank"] = first.map(ranks).values
    # Drop the first and last trip of each worker (cut by the window).
    trip_no = counts.index.get_level_values(1).to_series(index=counts.index)
    last = counts.groupby(level=0).apply(lambda g: g.index.get_level_values(1).max())
    keep = (trip_no > 1) & (trip_no < counts.index.get_level_values(0).map(last).values)
    return counts[keep]


cols = ["MiningMinerals", "ReturnMinerals", "ReturnStill", "ResetCollision", "MoveToMinerals", "MoveStill", "WaitForMinerals"]
summary = {}
for arg in sys.argv[1:]:
    name, run = arg.split("=")
    c = phases(run)
    for col in cols:
        if col not in c:
            c[col] = 0
    summary[name] = c[cols].mean().round(1)
    print(f"\n=== {name} {run}  trips {len(c)}")
    print(c.groupby("rank")[cols].mean().round(1).to_string())
print("\n=== all fields, mean frames per trip")
s = pd.DataFrame(summary)
s.loc["total"] = s.sum()
print(s.to_string())
