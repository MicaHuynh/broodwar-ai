"""Compare an OpenBW run of mine_lab with the same setup in the real game (docs/decisions/0069).

Per field by distance rank, over frames 2000-8000, real / OpenBW: the trip legs of
analyze_trip_legs.py and the brake distance of plot_return_targets.py.

Usage: uv run --project tools python tools/openbw_lab/compare.py <real run id> <openbw track.csv>
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from analyze_trip_legs import END, RAW, START, legs, motion  # noqa: E402

TOP_SPEED = 4.95


def brakes(track: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (_, field), g in track.sort_values(["worker_id", "frame"]).groupby(["worker_id", "patch_id"]):
        carry, order, frame = g.carrying.to_numpy(), g.order.to_numpy(), g.frame.to_numpy()
        x, y = g.x.to_numpy(), g.y.to_numpy()
        speed = np.hypot(g.vx.to_numpy(), g.vy.to_numpy())
        for d in np.where((carry[:-1] == 1) & (carry[1:] == 0))[0] + 1:
            s = d - 1
            while s > 0 and order[s - 1] == "ReturnMinerals":
                s -= 1
            if not START < frame[d] < END or d - s < 5:
                continue
            fast = [k for k in range(s, d) if speed[k] >= TOP_SPEED]
            b = fast[-1] if fast else max(range(s, d), key=lambda k: speed[k])
            rows.append((field, np.hypot(x[d - 1] - x[b], y[d - 1] - y[b])))
    return pd.DataFrame(rows, columns=["patch_id", "brake_dist"])


def summary(track: pd.DataFrame, ranks: pd.Series) -> pd.DataFrame:
    parts = legs(track, *motion(track))
    key = "patch_id" if "patch_id" in parts else "field"
    parts = parts.groupby(parts[key].map(ranks))[["back", "out", "wait", "stint"]].mean()
    brake = brakes(track)
    parts["brake_dist"] = brake.groupby(brake.patch_id.map(ranks)).brake_dist.mean()
    return parts


def main() -> None:
    run, sim = sys.argv[1], Path(sys.argv[2])
    ranks = pd.read_csv(RAW / run / "patches.csv").set_index("patch_id").dist_rank
    real = summary(pd.read_csv(RAW / run / "track.csv"), ranks)
    openbw = summary(pd.read_csv(sim), ranks)
    both = pd.concat({"real": real, "openbw": openbw}, axis=1).swaplevel(axis=1)
    print(both[list(real.columns)].round(1).to_string())
    print("mean", real.mean().round(1).to_dict(), openbw.mean().round(1).to_dict())


if __name__ == "__main__":
    main()
