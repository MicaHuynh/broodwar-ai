"""E0: time of one trip for every mineral field, and the verdicts for H3 and H4.

    uv run --project tools python tools/analyze_e0.py --commit <git hash of the bot>

Reads data/raw/ only and writes to tools/out/e0/. Thresholds come from experiments/e0.json,
the bootstrap uses a fixed seed and resamples whole matches.
"""

import argparse
import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
RAW = REPO / "data" / "raw"
OUT = REPO / "tools" / "out" / "e0"

SEED = 20261212
RESAMPLES = 10_000
PHASES = ["trip_frames", "move_frames", "wait_frames", "mine_frames", "return_frames", "other_frames"]
PATCH = ["start_clock", "patch_tile_x", "patch_tile_y"]


def load_config():
    text = (REPO / "experiments" / "e0.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))


def exclusion_reason(run, commit):
    if not str(run["bot"]).split("+")[-1].startswith(commit):
        return "other bot version"
    if str(run["git_dirty"]).lower() != "false":
        return "uncommitted changes"
    if run["complete"] != 1:
        return "match ended early"
    if pd.notna(run["enemy_seen_frame"]):
        return "enemy seen"
    if run["gathered"] != run["gathered_expected"]:
        return "mineral count mismatch"
    return ""


def load(commit, experiment="E0"):
    """All matches of an experiment on the test maps, and the trips of those that can be used."""
    runs, trips = [], []
    for folder in sorted(RAW.iterdir()):
        info = dict(
            line.split("=", 1) for line in (folder / "run.txt").read_text().splitlines() if "=" in line
        ) if (folder / "run.txt").exists() else {}
        if info.get("experiment") != experiment or not info.get("variant", "").endswith("-lab"):
            continue
        if not (folder / "runs.csv").exists():
            runs.append({"run_id": folder.name, "variant": info["variant"], "excluded": "no runs.csv"})
            continue

        run = pd.read_csv(folder / "runs.csv").iloc[0].to_dict()
        run["excluded"] = exclusion_reason(run, commit)
        runs.append(run)
        if not run["excluded"]:
            frame = pd.read_csv(folder / "trips.csv")
            frame["start_clock"], frame["variant"] = run["start_clock"], run["variant"]
            fields = pd.read_csv(folder / "patches.csv")[["tile_x", "tile_y", "center_dist"]]
            fields.columns = ["patch_tile_x", "patch_tile_y", "center_dist"]
            frame = frame.merge(fields, how="left")
            trips.append(frame)
    return pd.DataFrame(runs), pd.concat(trips, ignore_index=True)


def bootstrap(values_by_run, statistic, rng):
    """95% interval of a statistic of the trips, resampling whole matches."""
    ids = list(values_by_run)
    samples = [
        statistic(pd.concat([values_by_run[i] for i in rng.choice(ids, len(ids))])) for _ in range(RESAMPLES)
    ]
    return np.percentile(samples, [2.5, 97.5])


def spread_percent(trips):
    medians = trips.groupby(["patch_tile_x", "patch_tile_y"])["trip_frames"].median()
    return (medians.max() - medians.min()) / medians.min() * 100


def h3(trips, thresholds):
    low, high = thresholds["confirmMineMedianFrames"]
    off = thresholds["rejectMineMedianOffBy"]
    claim = (low + high) / 2
    by_run = {key: group for key, group in trips.groupby("run_id")}
    median = trips["mine_frames"].median()
    interval = bootstrap(by_run, lambda t: t["mine_frames"].median(), np.random.default_rng(SEED))
    per_run = trips.groupby("run_id")["mine_frames"].median()

    if abs(median - claim) > off:
        verdict = "rejected"
    elif low <= median <= high:
        verdict = "confirmed"
    else:
        verdict = "not enough evidence"
    return (
        f"H3 {verdict}: median mining phase {median:.1f} frames (95% CI {interval[0]:.1f}-{interval[1]:.1f}; "
        f"per match mean {per_run.mean():.1f}, sd {per_run.std():.2f})"
    )


def h4(trips, thresholds):
    above, below = thresholds["confirmSpreadPercentAbove"], thresholds["rejectSpreadPercentBelow"]
    lines, spreads = [], []
    for clock, group in trips.groupby("start_clock"):
        by_run = {key: g for key, g in group.groupby("run_id")}
        spread = spread_percent(group)
        interval = bootstrap(by_run, spread_percent, np.random.default_rng(SEED))
        spreads.append(spread)
        lines.append(f"  {clock}: slowest vs fastest field {spread:.1f}% (95% CI {interval[0]:.1f}-{interval[1]:.1f})")

    if all(s > above for s in spreads):
        verdict = "confirmed at every start position"
    elif all(s < below for s in spreads):
        verdict = "rejected"
    else:
        verdict = "mixed, see each start position"
    return "\n".join([f"H4 {verdict}:"] + lines)


def patch_table(trips):
    grouped = trips.groupby(PATCH + ["dist_rank", "edge_dist", "center_dist"])
    table = grouped["trip_frames"].size().rename("trips").to_frame()
    for phase in PHASES:
        table[f"{phase}_median"] = grouped[phase].median()
        table[f"{phase}_iqr"] = grouped[phase].quantile(0.75) - grouped[phase].quantile(0.25)
    table = table.reset_index()

    slope, intercept = np.polyfit(table["edge_dist"], table["trip_frames_median"], 1)
    table["residual"] = table["trip_frames_median"] - (slope * table["edge_dist"] + intercept)
    return table, slope, intercept


def explained(table, column):
    """R squared of a straight line from a distance measure to the median trip time."""
    return np.corrcoef(table[column], table["trip_frames_median"])[0, 1] ** 2


def plot(table, slope, intercept):
    figure, axes = plt.subplots(figsize=(8, 5))
    # Mirrored bases give almost equal points: shift each start a little so all stay visible.
    for i, (clock, group) in enumerate(table.groupby("start_clock")):
        axes.scatter(group["edge_dist"] + (i - 1.5) * 0.6, group["trip_frames_median"], label=clock,
                     marker="os^D"[i % 4], s=28, alpha=0.8)
    x = np.array([table["edge_dist"].min(), table["edge_dist"].max()])
    axes.plot(x, slope * x + intercept, color="grey", linewidth=1, label="linear fit")
    axes.set_xlabel("edge distance to the Nexus (pixels)")
    axes.set_ylabel("median trip time (frames)")
    axes.set_title("E0: trip time of each mineral field by distance")
    axes.legend(title="start")
    figure.tight_layout()
    figure.savefig(OUT / "trip_vs_distance.png", dpi=150)
    plt.close(figure)


def single_probe_check(single, locked):
    """Nearest field: one probe alone against the same field with all nine working."""
    rows = []
    for clock, group in single.groupby("start_clock"):
        fields = group[["patch_tile_x", "patch_tile_y"]].drop_duplicates()
        same = locked[locked["start_clock"] == clock].merge(fields)
        rows.append(f"  {clock}: alone {group['trip_frames'].median():.0f} frames ({len(group)} trips), "
                    f"with nine {same['trip_frames'].median():.0f} frames ({len(same)} trips)")
    return "\n".join(["Single probe against nine, on the same field:"] + rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the batch")
    commit = parser.parse_args().commit

    thresholds = load_config()["thresholds"]
    runs, trips = load(commit)
    OUT.mkdir(parents=True, exist_ok=True)
    runs.to_csv(OUT / "runs.csv", index=False)

    used = runs[runs["excluded"] == ""]
    locked = trips[trips["variant"] == "one-per-patch-lab"]
    single = trips[trips["variant"] == "single-probe-lab"]
    table, slope, intercept = patch_table(locked)
    table.to_csv(OUT / "patches.csv", index=False)
    plot(table, slope, intercept)

    excluded = runs[runs["excluded"] != ""]["excluded"].value_counts()
    summary = "\n".join([
        f"bot {commit}: {len(used)} matches used "
        f"({used.groupby(['variant', 'start_clock']).size().to_dict()}), "
        f"{len(runs) - len(used)} excluded {excluded.to_dict()}",
        f"trips: {len(locked)} with nine probes, {len(single)} alone; "
        f"longest trip {trips['trip_frames'].max()} frames, longest wait {trips['wait_frames'].max()}, "
        f"retargets {trips['retargets'].sum()}",
        h3(locked, thresholds["h3"]),
        h4(locked, thresholds["h4"]),
        single_probe_check(single, locked),
        f"linear fit: trip = {slope:.3f} * edge_dist + {intercept:.1f}; "
        f"largest residual {table['residual'].abs().max():.1f} frames",
        f"R2 of the trip median: nearest edge to nearest edge {explained(table, 'edge_dist'):.2f}, "
        f"centre to centre {explained(table, 'center_dist'):.2f}",
    ])
    (OUT / "summary.txt").write_text(summary + "\n", encoding="utf-8")
    print(summary)
    print(table[PATCH + ["dist_rank", "edge_dist", "trips", "trip_frames_median", "trip_frames_iqr",
                         "move_frames_median", "mine_frames_median", "return_frames_median", "residual"]]
          .round(1).to_string(index=False))


if __name__ == "__main__":
    main()
