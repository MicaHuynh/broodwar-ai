import sys

import numpy as np
import pandas as pd

RAW = r"C:\Project\Broodwar AI\data\raw"
run = sys.argv[1]
t = pd.read_csv(f"{RAW}\\{run}\\track.csv")
ranks = pd.read_csv(f"{RAW}\\{run}\\patches.csv").set_index("patch_id")["dist_rank"]
t = t[(t.frame >= 2000) & (t.frame < 8000)].sort_values(["worker_id", "frame"]).reset_index(drop=True)
t["moved"] = (t.groupby("worker_id").x.diff().fillna(1) != 0) | (t.groupby("worker_id").y.diff().fillna(1) != 0)
t["prev"] = t.groupby("worker_id").order.shift()
by_frame = {f: g for f, g in t.groupby("frame")}

rows = []
starts = t[(t.order == "MoveToMinerals") & (t.prev == "ReturnMinerals")]
for _, s in starts.iterrows():
    part = t[(t.worker_id == s.worker_id) & (t.frame >= s.frame) & (t.frame < s.frame + 40)]
    still = 0
    for m in part.moved:
        if m:
            break
        still += 1
    g = by_frame[s.frame]
    others = g[g.worker_id != s.worker_id]
    d = np.hypot(others.x - s.x, others.y - s.y)
    near = others[d < 24]
    rows.append(dict(rank=ranks[s.patch_id], still=still, nearest=round(d.min(), 1), near=len(near),
                     near_orders="|".join(sorted(near.order)), angle=round(s.angle, 2),
                     dx=int(s.x) - 0, dy=int(s.y)))
a = pd.DataFrame(rows)
a["stall"] = a.still >= 10
print("legs", len(a), "stalls", int(a.stall.sum()))
print(a.groupby("stall")[["nearest", "near"]].describe().round(1).to_string())
print("\nby rank: stall share and nearest probe")
print(a.groupby("rank").agg(stall=("stall", "mean"), nearest_stall=("nearest", lambda s: s[a.loc[s.index, "stall"]].mean()),
                            nearest_ok=("nearest", lambda s: s[~a.loc[s.index, "stall"]].mean())).round(2).to_string())
print("\nwhat is near when it stalls:")
print(a[a.stall].near_orders.value_counts().head(8).to_string())
print("\nwhat is near when it does not:")
print(a[~a.stall].near_orders.value_counts().head(8).to_string())
print("\nstall share by start position, field 2 and 3:")
for r in (2, 3, 7):
    sub = a[a["rank"] == r]
    print(r, sub.groupby(["dx", "dy"]).stall.agg(["mean", "count"]).to_string())
