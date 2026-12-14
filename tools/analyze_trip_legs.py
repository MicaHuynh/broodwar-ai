"""Split each trip into legs and compare every leg with a worker at full speed (docs/decisions/0061).

For each run given, and each field by distance rank, over frames 2000-8000, the means per trip of:
- back: frames from the end of a stint to the delivery (carrying turns 0);
- back_ideal: frames a worker would need for the straight line from the field to the delivery spot,
  starting from rest with the measured acceleration and top speed;
- still: frames standing still right after delivery;
- out: frames from the delivery to the arrival (first WaitForMinerals or MiningMinerals frame);
- out_ideal: as back_ideal for the straight line from the delivery spot to the arrival spot;
- wait: frames from the arrival to the start of the next stint at the field;
- stint: frames of the next stint.
Top speed and acceleration are measured from the run itself (the 99th percentile of speed, and the
median speed gain per frame while speeding up).

Usage: uv run --project tools python tools/analyze_trip_legs.py <run_id> [<run_id> ...]
"""

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
START, END = 2000, 8000
ARRIVE = ("MiningMinerals", "WaitForMinerals")


def ideal_frames(distance: float, top: float, accel: float) -> float:
    """Frames to cover a distance from rest, speeding up at accel until top speed."""
    ramp = top * top / (2 * accel)
    if distance <= ramp:
        return math.sqrt(2 * distance / accel)
    return top / accel + (distance - ramp) / top


def motion(track: pd.DataFrame) -> tuple[float, float]:
    speed = np.hypot(track.vx, track.vy)
    top = float(np.percentile(speed[speed > 0], 99))
    gain = track.assign(s=speed).groupby("worker_id").s.diff()
    accel = float(gain[(gain > 0.05) & (speed < top * 0.8)].median())
    return top, accel


def legs(track: pd.DataFrame, top: float, accel: float) -> pd.DataFrame:
    rows = []
    for _, g in track.sort_values(["worker_id", "frame"]).groupby("worker_id"):
        mining = (g.order == "MiningMinerals").to_numpy()
        arrive = g.order.isin(ARRIVE).to_numpy()
        carry = g.carrying.to_numpy()
        frame, x, y = g.frame.to_numpy(), g.x.to_numpy(), g.y.to_numpy()
        speed = np.hypot(g.vx.to_numpy(), g.vy.to_numpy())
        target = g.target_id.to_numpy()
        n, i = len(g), 1
        while i < n:
            if not (mining[i - 1] and not mining[i] and START < frame[i] < END - 400):
                i += 1
                continue
            d = i
            while d < n and carry[d]:
                d += 1
            a = d
            while a < n and not arrive[a]:
                a += 1
            m = a
            while m < n and not mining[m]:
                m += 1
            e = m
            while e < n and mining[e]:
                e += 1
            if e >= n:
                break
            still = 0
            while d + still < n and speed[d + still] < 0.05 and not arrive[d + still]:
                still += 1
            rows.append(dict(
                field=target[i - 1],
                back=frame[d] - frame[i - 1] - 1,
                back_ideal=ideal_frames(math.dist((x[i - 1], y[i - 1]), (x[d], y[d])), top, accel),
                still=still,
                out=frame[a] - frame[d],
                out_ideal=ideal_frames(math.dist((x[d], y[d]), (x[a], y[a])), top, accel),
                wait=frame[m] - frame[a],
                stint=frame[e] - frame[m]))
            i = m
    return pd.DataFrame(rows)


def report(run_id: str) -> None:
    run = RAW / run_id
    track = pd.read_csv(run / "track.csv")
    meta = pd.read_csv(run / "runs.csv").iloc[0]
    ranks = pd.read_csv(run / "patches.csv").set_index("patch_id").dist_rank
    top, accel = motion(track)
    t = legs(track, top, accel)
    t["rank"] = t.field.map(ranks)
    out = t.groupby("rank").agg(
        trips=("back", "size"), back=("back", "mean"), back_ideal=("back_ideal", "mean"),
        still=("still", "mean"), out=("out", "mean"), out_ideal=("out_ideal", "mean"),
        wait=("wait", "mean"), stint=("stint", "mean"))
    out.loc["all"] = t.drop(columns=["field", "rank"]).mean().reindex(out.columns)
    out.loc["all", "trips"] = len(t)
    print(f"{run_id} {meta.experiment} {meta.variant} top speed {top:.2f} px/frame, accel {accel:.3f}")
    print(out.round(1).to_string(), "\n")


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        report(arg)
