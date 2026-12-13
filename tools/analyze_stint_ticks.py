"""Why some mining stints last 77 frames and others 82 or more: the 9 frame order beat and its reset.

    uv run --project tools python tools/analyze_stint_ticks.py

docs/decisions/0044. Reads every tracked match of S21 to S27 in data/raw/ (two probes on one field at
5h) and writes tools/out/stint_ticks/. A stint ends on the first beat of the miner at or after the
frame before its order timer reads 0. Beats come every 9 frames from the start of the stint, until
the frame that is 7 modulo 150, where every unit gets a new beat whose phase stays fixed per probe
for the whole match.
"""

from collections import Counter

import pandas as pd

from analyze_e0 import RAW, REPO

EXPERIMENTS = {"S21", "S22", "S23", "S24", "S25", "S26", "S27"}
BEAT, RESET_PERIOD, RESET_AT = 9, 150, 7


def stints():
    rows = []
    for folder in sorted(RAW.iterdir()):
        if not (folder / "runs.csv").exists():
            continue
        run = pd.read_csv(folder / "runs.csv").iloc[0]
        if run["experiment"] not in EXPERIMENTS:
            continue
        t = pd.read_csv(folder / "track.csv").sort_values(["worker_id", "frame"])
        t = t[(t["frame"] >= 1500) & (t["frame"] < 8000)]
        t = t.assign(run=(t["order"] != t.groupby("worker_id")["order"].shift()).cumsum())
        for _, s in t[t["order"] == "MiningMinerals"].groupby("run"):
            timed = s[s["order_timer"] > 0]
            if len(s) < 60 or s["frame"].min() < 2000 or len(timed) < 20 or timed["frame"].min() - s["frame"].min() != 1:
                continue
            start, end = int(s["frame"].min()), int(s["frame"].max())
            reset = start + (RESET_AT - start) % RESET_PERIOD
            rows.append(dict(match=run["run_id"], variant=f"{run['experiment']} {run['variant']}",
                             worker=int(s["worker_id"].iloc[0]), start=start, end=end, length=len(s),
                             timer_zero=int(timed["frame"].max()) + 1, reset=reset if reset <= end else None))
    return pd.DataFrame(rows)


def predicted_end(row, phase):
    """First beat at or after the frame before the timer reads 0."""
    if pd.isna(row.reset) or row.reset > row.timer_zero - 1:
        anchor = row.start
    else:
        anchor = int(row.reset) + phase[(row.match, row.worker)]
    frame = row.timer_zero - 1
    while (frame - anchor) % BEAT:
        frame += 1
    return frame


def main():
    out = REPO / "tools" / "out" / "stint_ticks"
    out.mkdir(parents=True, exist_ok=True)
    d = stints()
    d["crosses_reset"] = d["reset"].notna()
    print(f"stints: {len(d)}")
    print(d.groupby("crosses_reset")["length"].agg(lambda x: x.value_counts().sort_index().to_dict()).to_string())

    crossed = d[d["crosses_reset"]].assign(beat=lambda h: ((h["end"] - h["reset"]) % BEAT).astype(int))
    per_probe = crossed.groupby(["match", "worker"])["beat"]
    print(f"\nprobes whose beat after a reset is always the same: {(per_probe.nunique() == 1).sum()} of {per_probe.ngroups}")
    phase = per_probe.agg(lambda x: x.mode()[0]).to_dict()

    d["error"] = [row.end - predicted_end(row, phase) for row in d.itertuples()]
    errors = Counter(d["error"])
    print(f"actual end minus predicted: {sorted(errors.items())}; exact {errors[0] / len(d):.1%}")
    d.to_csv(out / "stints.csv", index=False)


if __name__ == "__main__":
    main()
