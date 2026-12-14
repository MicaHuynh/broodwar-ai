"""Where workers aim and brake on the way back to the depot (docs/decisions/0064).

For one SCV run and one probe run of the 16 placed workers at 2h Astral Balance (track.csv with the
move_x/move_y columns), for every trip back over frames 2000-8000:
- target: the move target (BWAPI getTargetPosition) in the last ReturnMinerals frame;
- brake: the position in the last frame at top speed (or at the peak speed) before delivery;
- brake_dist: distance from brake to target, and arrive_speed: speed in the last ReturnMinerals frame.

Writes tools/out/s51/return_targets.csv (one row per trip), return_targets_by_rank.csv and
return_targets.png (depot box, the box a worker's center touches, fields by rank, targets and brake
points).

Usage: uv run --project tools python tools/plot_return_targets.py <scv_run_id> <probe_run_id>
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "tools" / "out" / (sys.argv[3] if len(sys.argv) > 3 else "s51")
START, END = 2000, 8000
TOP_SPEED = 4.95
WORKER_HALF = 11
# Depot center at 2h Astral Balance and the depot's dimensions (left/right, up/down) from BWAPI.
CENTER = (3776, 400)
DEPOTS = {"SCV": ("Command Center", 58, 41), "Probe": ("Nexus", 56, 39)}


def trips(run_id: str, worker: str) -> pd.DataFrame:
    t = pd.read_csv(RAW / run_id / "track.csv").sort_values(["worker_id", "frame"])
    ranks = pd.read_csv(RAW / run_id / "patches.csv").set_index("patch_id").dist_rank
    rows = []
    for _, g in t.groupby("worker_id"):
        carry = g.carrying.to_numpy()
        order = g.order.to_numpy()
        frame = g.frame.to_numpy()
        x, y = g.x.to_numpy(), g.y.to_numpy()
        mx, my = g.move_x.to_numpy(), g.move_y.to_numpy()
        speed = np.hypot(g.vx.to_numpy(), g.vy.to_numpy())
        for d in np.where((carry[:-1] == 1) & (carry[1:] == 0))[0] + 1:
            if not START < frame[d] < END:
                continue
            s = d - 1
            while s > 0 and order[s - 1] == "ReturnMinerals":
                s -= 1
            leg = range(s, d)
            if len(leg) < 5:
                continue
            fast = [k for k in leg if speed[k] >= TOP_SPEED]
            b = fast[-1] if fast else max(leg, key=lambda k: speed[k])
            tx, ty = mx[d - 1], my[d - 1]
            rows.append(dict(worker=worker, rank=ranks.get(g.patch_id.iloc[d]), target_x=tx, target_y=ty,
                             brake_x=x[b], brake_y=y[b], brake_dist=float(np.hypot(x[b] - tx, y[b] - ty)),
                             brake_frames=d - b, arrive_speed=speed[d - 1],
                             deliver_x=x[d - 1], deliver_y=y[d - 1]))
    return pd.DataFrame(rows)


def draw(ax, d: pd.DataFrame, worker: str, fields: pd.DataFrame) -> None:
    name, w, h = DEPOTS[worker]
    cx, cy = CENTER
    ax.add_patch(Rectangle((cx - w, cy - h), 2 * w, 2 * h, fill=True, color="0.85", label=f"{name} box"))
    ax.add_patch(Rectangle((cx - w - WORKER_HALF, cy - h - WORKER_HALF), 2 * (w + WORKER_HALF), 2 * (h + WORKER_HALF),
                           fill=False, ls="--", color="0.4", label="worker center on contact"))
    cmap = plt.get_cmap("tab10")
    for _, f in fields.iterrows():
        r = int(f.dist_rank)
        ax.add_patch(Rectangle((f.px_x, f.px_y), 64, 32, fill=True, color=cmap(r - 1), alpha=0.35))
        ax.text(f.px_x + 32, f.px_y + 17, str(r), ha="center", va="center", fontsize=10, weight="bold")
    for r, g in d.groupby("rank"):
        c = cmap(int(r) - 1)
        ax.scatter(g.brake_x, g.brake_y, s=6, color=c, alpha=0.35)
        tg = g.groupby(["target_x", "target_y"]).size().reset_index(name="n")
        ax.scatter(tg.target_x, tg.target_y, s=12 + tg.n * 4, color=c, edgecolor="k", linewidth=0.6, zorder=3)
        ax.plot([g.brake_x.mean(), g.target_x.mean()], [g.brake_y.mean(), g.target_y.mean()], color=c, lw=1.5)
    ax.scatter([], [], s=6, color="0.5", label="brake start (one per trip)")
    ax.scatter([], [], s=40, color="0.5", edgecolor="k", label="move target (size = trips)")
    ax.set_title(f"{worker}: move targets and brake points by field rank")
    ax.set_xlim(3690, 4080)
    ax.set_ylim(640, 330)
    ax.set_aspect("equal")
    ax.legend(loc="lower left", fontsize=7)


def main() -> None:
    scv_run, probe_run = sys.argv[1], sys.argv[2]
    OUT.mkdir(parents=True, exist_ok=True)
    d = pd.concat([trips(scv_run, "SCV"), trips(probe_run, "Probe")])
    d.to_csv(OUT / "return_targets.csv", index=False)
    by = d.groupby(["worker", "rank"]).agg(trips=("brake_dist", "size"), brake_dist=("brake_dist", "mean"),
                                           brake_frames=("brake_frames", "mean"),
                                           arrive_speed=("arrive_speed", "mean")).round(1)
    by.to_csv(OUT / "return_targets_by_rank.csv")
    print(by.unstack(0).to_string())
    fig, axes = plt.subplots(1, 2, figsize=(15, 7.5))
    for ax, (worker, run) in zip(axes, (("SCV", scv_run), ("Probe", probe_run))):
        fields = pd.read_csv(RAW / run / "patches.csv")
        draw(ax, d[d.worker == worker], worker, fields)
    fig.tight_layout()
    fig.savefig(OUT / "return_targets.png", dpi=120)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
