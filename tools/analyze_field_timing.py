"""Per field timing from frame by frame matches (docs/decisions/0052, 0055).

For each run given, and each field by distance rank, over frames 2000-8000:
- away: frames from the end of a stint to the probe's next arrival (first WaitForMinerals or
  MiningMinerals frame), the waiting at the field left out (docs/decisions/0030);
- post: frames the probe stands still right after it delivers, and stall, the share of trips
  where that lasts 10 frames or more;
- busy: share of frames the field is mined.

Field ids change from match to match, so fields are compared by rank.

Usage: uv run --project tools python tools/analyze_field_timing.py <run_id> [<run_id> ...]
"""

import sys
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
START, END = 2000, 8000
STALL_FRAMES = 10


def trips(track: pd.DataFrame) -> pd.DataFrame:
    """One row per trip: the field mined before it, away frames and the still frames after delivery."""
    track = track.sort_values(["worker_id", "frame"]).reset_index(drop=True)
    still = (track.x == track.groupby("worker_id").x.shift()) & (track.y == track.groupby("worker_id").y.shift())
    track = track.assign(still=still)
    rows = []
    for _, g in track.groupby("worker_id"):
        mining = (g.order == "MiningMinerals").to_numpy()
        arrive = g.order.isin(["MiningMinerals", "WaitForMinerals"]).to_numpy()
        carry = g.carrying.to_numpy()
        still = g.still.to_numpy()
        frame = g.frame.to_numpy()
        target = g.target_id.to_numpy()
        n, i = len(g), 1
        while i < n:
            if mining[i - 1] and not mining[i] and START < frame[i] < END - 300:
                j = i
                while j < n and carry[j]:
                    j += 1
                a = j
                while a < n and not arrive[a]:
                    a += 1
                if a >= n:
                    break
                post, k = 0, j
                while k < n and not carry[k] and still[k]:
                    post, k = post + 1, k + 1
                rows.append(dict(field=target[i - 1], away=frame[a] - frame[i - 1] - 1, post=post))
                i = a
            i += 1
    return pd.DataFrame(rows)


def per_field(run_id: str) -> pd.DataFrame:
    run = RAW / run_id
    ranks = pd.read_csv(run / "patches.csv").set_index("patch_id").dist_rank
    track = pd.read_csv(run / "track.csv")
    t = trips(track)
    table = t.groupby("field").agg(
        away=("away", "mean"), away_sd=("away", "std"), post=("post", "mean"),
        stall=("post", lambda s: (s >= STALL_FRAMES).mean() * 100), trips=("away", "size"))
    mined = track[(track.order == "MiningMinerals") & (track.frame >= START) & (track.frame < END)]
    table["busy"] = mined.groupby("target_id").frame.nunique() / ((END - START) / 100)
    table["rank"] = [ranks[f] for f in table.index]
    return table.set_index("rank").sort_index().round(1)


def main() -> None:
    for run_id in sys.argv[1:]:
        info = pd.read_csv(RAW / run_id / "runs.csv").iloc[0]
        print(f"\n{run_id} {info.experiment} {info.variant} {info.start_clock} "
              f"income {int(info.gathered - info.gathered_2000)}")
        print(per_field(run_id).to_string())


if __name__ == "__main__":
    main()
