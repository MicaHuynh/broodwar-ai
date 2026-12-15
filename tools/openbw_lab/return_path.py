"""The last path waypoint before the depot on every trip back in OpenBW (docs/decisions/0069).

For each field and distinct (waypoint, destination) pair over frames 2000-8000: how many trips used
it, how far the waypoint is from the destination (OpenBW sets flag 0x40, so the worker brakes for the
waypoint, when that is under 16), whether 0x40 was seen, the mean distance to the waypoint where the
worker left top speed, and the mean frames from the end of the stint to the delivery.

Usage: uv run --project tools python tools/openbw_lab/return_path.py <patches.csv> <openbw track.csv>
"""

import sys

import numpy as np
import pandas as pd


def main() -> None:
    ranks = pd.read_csv(sys.argv[1]).set_index("patch_id").dist_rank
    t = pd.read_csv(sys.argv[2], keep_default_na=False, low_memory=False)
    rows = []
    for (_, field), g in t.groupby(["worker_id", "patch_id"]):
        g = g.reset_index(drop=True)
        for _, trip in g[g.order == "ReturnMinerals"].groupby((g.order != "ReturnMinerals").cumsum()):
            if not 2000 < trip.frame.iloc[0] < 7900:
                continue
            leg = trip[trip["flags"] & 0x10 != 0]
            last = trip.iloc[-1]
            if leg.empty:
                continue
            wp = leg.iloc[-1]
            fast = trip[trip.speed >= 4.95]
            brake = fast.iloc[-1] if len(fast) else trip.iloc[trip.speed.argmax()]
            rows.append(dict(
                rank=ranks[field], waypoint=(wp.waypoint_x, wp.waypoint_y), destination=(last.move_x, last.move_y),
                gap=np.hypot(wp.waypoint_x - last.move_x, wp.waypoint_y - last.move_y),
                flag40=bool((trip["flags"] & 0x40).any()),
                brake=np.hypot(brake.x - last.move_x, brake.y - last.move_y),
                back=len(trip)))
    d = pd.DataFrame(rows)
    out = d.groupby(["rank", "waypoint", "destination", "flag40"]).agg(
        trips=("gap", "size"), gap=("gap", "mean"), brake=("brake", "mean"), back=("back", "mean"))
    print(out[out.trips >= 3].round(1).to_string())


if __name__ == "__main__":
    main()
