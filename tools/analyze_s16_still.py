import sys

import pandas as pd

RAW = r"C:\Project\Broodwar AI\data\raw"


def split(run):
    t = pd.read_csv(f"{RAW}\\{run}\\track.csv")
    ranks = pd.read_csv(f"{RAW}\\{run}\\patches.csv").set_index("patch_id")["dist_rank"]
    t = t[(t.frame >= 2000) & (t.frame < 8000)].sort_values(["worker_id", "frame"]).reset_index(drop=True)
    t["moved"] = (t.groupby("worker_id").x.diff().fillna(1) != 0) | (t.groupby("worker_id").y.diff().fillna(1) != 0)
    # A leg to the field: consecutive MoveToMinerals or ResetCollision frames.
    leg = t.order.isin(["MoveToMinerals", "ResetCollision"])
    t["leg"] = (leg != leg.groupby(t.worker_id).shift()).cumsum()
    rows = []
    for (w, _), part in t[leg].groupby(["worker_id", "leg"]):
        m = part.moved.to_numpy()
        n = len(m)
        head = 0
        while head < n and not m[head]:
            head += 1
        tail = 0
        while tail < n - head and not m[n - 1 - tail]:
            tail += 1
        mid = int((~m).sum()) - head - tail
        rows.append((ranks.get(part.patch_id.iloc[0], -1), n, head, mid, tail))
    return pd.DataFrame(rows, columns=["rank", "frames", "still_start", "still_mid", "still_end"])


for arg in sys.argv[1:]:
    name, run = arg.split("=")
    d = split(run)
    d = d[(d.frames > 3) & (d.frames < 120)]
    print(f"\n=== {name}  legs {len(d)}")
    print(d.groupby("rank")[["frames", "still_start", "still_mid", "still_end"]].mean().round(1).to_string())
    print("all:", d[["frames", "still_start", "still_mid", "still_end"]].mean().round(2).to_dict())
    print("still_start distribution:", (d.still_start // 5 * 5).value_counts().sort_index().to_dict())
