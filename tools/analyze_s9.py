"""S9: the 4 frame detour against lock only with 9 to 27 probes, one start position.

    uv run --project tools python tools/analyze_s9.py --commit <git hash of the bot>

Reads data/raw/ only and writes to tools/out/s9/. Income is the minerals gathered from frame
2000 to 8000. The threshold comes from experiments/s9-lock-09.json and was fixed before the run.
One match per setting.
"""

import argparse
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analyze_e0 import REPO
from analyze_s4 import load

OUT = REPO / "tools" / "out" / "s9"
FIELDS = 9


def threshold():
    text = (REPO / "experiments" / "s9-lock-09.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]["keepGainPercent"]


def draw(table):
    figure, (top, bottom) = plt.subplots(2, 1, figsize=(7, 6.5), sharex=True)
    for kind in ["lock", "detour"]:
        top.plot(table.index, table[kind], marker="o", label=kind)
    top.set(ylabel="minerals, frames 2000-8000", title="S9: detour against lock only at 5h")
    top.legend()
    bottom.bar(table.index, table["gain_percent"])
    bottom.axhline(threshold(), color="grey", linewidth=0.8, linestyle=":")
    bottom.axhline(0, color="black", linewidth=0.8)
    bottom.set(xlabel="probes", ylabel="detour gain (percent)")
    for axes in (top, bottom):
        for count in (2 * FIELDS,):
            axes.axvline(count, color="grey", linewidth=0.5, linestyle=":")
    figure.savefig(OUT / "detour.png", dpi=150, bbox_inches="tight")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    commit = parser.parse_args().commit

    runs, trips = load(commit, "S9")
    runs = runs.assign(income=runs["gathered"] - runs["gathered_2000"], kind=runs["variant"].str.split("-").str[0])
    table = runs.pivot(index="workers", columns="kind", values="income")[["lock", "detour"]]
    table["gain_percent"] = (table["detour"] / table["lock"] - 1) * 100
    trips = trips.assign(kind=trips["variant"].str.split("-").str[0],
                         workers=trips["variant"].str.split("-").str[1].astype(int))
    trip = trips[trips["start_frame"] >= 2000].groupby(["workers", "kind"])["trip_frames"].mean().unstack()
    table = table.join(trip.add_prefix("trip_"))

    OUT.mkdir(parents=True, exist_ok=True)
    table.round(2).to_csv(OUT / "levels.csv")
    draw(table)

    print(f"matches used: {len(runs)}, with missed deliveries: {(runs['gathered'] != runs['gathered_expected']).sum()}")
    print(table.round(2).to_string())
    passed = list(table.index[table["gain_percent"] >= threshold()])
    print(f"\nlevels where the detour passes: {passed}")


if __name__ == "__main__":
    main()
