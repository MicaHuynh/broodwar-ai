"""Which mineral fields make their probe stall, per match and per cargo, with a map of one base.

    uv run --project tools python tools/stall_map.py --commit <hash> [<hash> ...] --clock 5h

Uses the matches with track.csv in which probes are only locked to a field (E0 one per patch and
the E5 baseline). Writes tools/out/stall/. The map is drawn to scale from the recorded positions.
"""

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch, Rectangle

from analyze_e0 import OUT, RAW, load
from analyze_e0_track import first_at_least

STALL_FRAMES = 12  # departures take either 2-8 or 18-22 frames
LOCKED = [("E0", "one-per-patch-lab"), ("E5", "lock-lab")]
PATCH_TILE = ["patch_tile_x", "patch_tile_y"]
# Unit sizes in pixels from the centre: left, up, right, down.
MINERAL_BOX = (32, 16, 31, 15)
NEXUS_BOX = (56, 39, 56, 39)
PROBE_BOX = (11, 11, 11, 11)
STYLES = {
    (False, False): ("#cfe8cf", "no stall"),
    (True, False): ("#f4a259", "stalls leaving the Nexus"),
    (False, True): ("#9d7fd1", "stalls leaving the field"),
    (True, True): ("#d9534f", "stalls at both ends"),
}


def departures(track):
    """Every departure of one probe: which cargo, from where, and how long until it moved 2 px."""
    x, y, order = track["x"].to_numpy(), track["y"].to_numpy(), track["order"].to_numpy()
    carrying = track["carrying"].to_numpy()
    mining = order == "MiningMinerals"
    left_field = np.flatnonzero(mining[:-1] & ~mining[1:]) + 1
    left_nexus = np.flatnonzero((carrying[:-1] == 1) & (carrying[1:] == 0)) + 1
    for place, starts in (("field", left_field), ("nexus", left_nexus)):
        for cargo, start in enumerate(starts, 1):
            moved = np.hypot(x[start:] - x[start], y[start:] - y[start]) >= 2
            frames = first_at_least(moved, -1)
            if frames >= 0:
                yield place, cargo, frames, x[start], y[start]


def collect(commits):
    """One row per departure, and the patches.csv rows of the matches used."""
    rows, fields = [], []
    for commit in commits:
        for experiment, variant in LOCKED:
            try:
                runs, _ = load(commit, experiment)
            except ValueError:  # no match of this experiment with this bot
                continue
            for run in runs[(runs["excluded"] == "") & (runs["variant"] == variant)].itertuples():
                folder = RAW / run.run_id
                patches = pd.read_csv(folder / "patches.csv").assign(start_clock=run.start_clock)
                fields.append(patches)
                tiles = patches.set_index("patch_id")[["tile_x", "tile_y"]]
                for _, track in pd.read_csv(folder / "track.csv").groupby("worker_id"):
                    tile = tiles.loc[track["patch_id"].iloc[0]]
                    for departure in departures(track):
                        rows.append((run.run_id, run.start_clock, tile["tile_x"], tile["tile_y"], *departure))
    table = pd.DataFrame(rows, columns=["run_id", "start_clock", *PATCH_TILE, "place", "cargo", "frames", "x", "y"])
    table["stall"] = table["frames"] >= STALL_FRAMES
    return table, pd.concat(fields).drop_duplicates(["start_clock", "tile_x", "tile_y"])


def box(axes, centre, size, **style):
    left, up, right, down = size
    axes.add_patch(Rectangle((centre[0] - left, centre[1] - up), left + right + 1, up + down + 1, **style))


def draw(table, fields, clock, nexus):
    share = table[table["start_clock"] == clock].groupby(PATCH_TILE + ["place"])["stall"].mean()
    base = fields[fields["start_clock"] == clock].sort_values("dist_rank")

    figure, axes = plt.subplots(figsize=(8, 9))
    box(axes, nexus, NEXUS_BOX, facecolor="#d0d7e1", edgecolor="black")
    axes.text(*nexus, "Nexus", ha="center", va="center", fontsize=11)
    for field in base.itertuples():
        key = tuple(bool(share.get((field.tile_x, field.tile_y, place), 0) > 0.5) for place in ("nexus", "field"))
        box(axes, (field.px_x, field.px_y), MINERAL_BOX, facecolor=STYLES[key][0], edgecolor="black")
        axes.text(field.px_x, field.px_y, f"#{field.dist_rank}", ha="center", va="center", fontsize=10)

    # The way of each probe: from where it delivers to where it mines.
    spots = table[table["start_clock"] == clock].groupby(PATCH_TILE + ["place"])[["x", "y"]].median()
    for field in base.itertuples():
        start, end = spots.loc[(field.tile_x, field.tile_y, "nexus")], spots.loc[(field.tile_x, field.tile_y, "field")]
        stalls = share.get((field.tile_x, field.tile_y, "nexus"), 0) > 0.5
        axes.plot([start["x"], end["x"]], [start["y"], end["y"]], marker="o", markersize=4,
                  color="#d9480f" if stalls else "#888888", linewidth=1.8 if stalls else 1)
        axes.annotate(f"{field.dist_rank}", (start["x"], start["y"]), fontsize=8, xytext=(-9, -3),
                      textcoords="offset points", color="#d9480f" if stalls else "#555555")

    axes.legend(handles=[Patch(facecolor=c, edgecolor="black", label=t) for c, t in STYLES.values()],
                loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=2)
    axes.set_xlim(nexus[0] - 130, base["px_x"].max() + 60)
    axes.set_ylim(base["px_y"].max() + 50, base["px_y"].min() - 50)  # screen coordinates
    axes.set_aspect("equal")
    axes.set_title(f"Start {clock}: fields by where their probe stalls\n(number = distance rank, pixels)")
    figure.tight_layout()
    figure.savefig(OUT.parent / "stall" / f"stall_map_{clock}.png", dpi=150)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, nargs="+", help="git hashes of the bots to use")
    parser.add_argument("--clock", default="5h", help="start position to draw")
    args = parser.parse_args()

    table, fields = collect(args.commit)
    out = OUT.parent / "stall"
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "departures.csv", index=False)

    per_run = table.groupby(["start_clock", "place"] + PATCH_TILE + ["run_id"])["stall"].mean()
    per_field = per_run.groupby(["start_clock", "place"] + PATCH_TILE).agg(["min", "max", "size"])
    print(f"{table['run_id'].nunique()} matches, {len(table)} departures")
    print("matches per field:", sorted(per_field["size"].unique()))
    for name, mask in (("stall in every match", per_field["min"] > 0.5), ("stall in no match", per_field["max"] <= 0.5)):
        print(f"{name}: {mask.groupby(['start_clock', 'place']).sum().to_dict()}")
    print("fields whose answer differs between matches:", int(((per_field["min"] <= 0.5) & (per_field["max"] > 0.5)).sum()))

    by_field = table.groupby(["start_clock", "place"] + PATCH_TILE)["stall"].transform("mean") > 0.5
    print("\nstall share by cargo number, fields that stall / other fields")
    cargo = table.assign(stalling_field=by_field, cargo=table["cargo"].clip(upper=6))
    print(cargo.groupby(["place", "stalling_field", "cargo"])["stall"].agg(["mean", "count"]).round(3).to_string())

    own = pd.read_csv(RAW / table[table["start_clock"] == args.clock]["run_id"].iloc[0] / "patches.csv")
    print(f"\nfields at {args.clock}:")
    share = table[table["start_clock"] == args.clock].groupby(PATCH_TILE + ["place"])["stall"].mean().unstack("place")
    ranks = own.set_index(["tile_x", "tile_y"])["dist_rank"]
    share.index.names = ["tile_x", "tile_y"]
    print(share.join(ranks).sort_values("dist_rank").round(2).to_string())

    # Nexus centre: four start positions on Circuit Breaker, found once in the survey.
    centres = {"2h": (3808, 336), "5h": (3808, 3824), "7h": (288, 3824), "10h": (288, 336)}
    draw(table, fields, args.clock, centres[args.clock])


if __name__ == "__main__":
    main()
