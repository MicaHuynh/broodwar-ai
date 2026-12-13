"""S13: how long before the field to order the gather again, 9 probes at 5h.

    uv run --project tools python tools/analyze_s13.py --commit <git hash of the bot>
    uv run --project tools python tools/analyze_s13.py --commit <hash> --experiment S14

S14 (docs/decisions/0028) learns the lead per field instead of turning frames into pixels.

Reads data/raw/ only and writes to tools/out/<experiment>/. For every arrival at a field (MoveToMinerals
turning into WaitForMinerals or MiningMinerals) it counts the frames the probe stood still at the
end of MoveToMinerals, and, when the gather was ordered again on that trip, the real lead: frames
from that command to the frame the probe stopped. Thresholds come from experiments/<experiment>-none.json
and were fixed before the run (docs/decisions/0027). One match per setting.
"""

import argparse
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from analyze_e0 import RAW, REPO
from analyze_s4 import load

ARRIVED = ("WaitForMinerals", "MiningMinerals")
WINDOW = (2000, 8000)
MAX_LEAD = 40  # frames; a resend further back belongs to an earlier part of the trip


def thresholds(experiment):
    text = (REPO / "experiments" / f"{experiment.lower()}-none.json").read_text(encoding="utf-8")
    return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))["thresholds"]


def arrivals(run_id):
    """One row per arrival: still frames before it, and the lead of the resend on that trip."""
    track = pd.read_csv(RAW / run_id / "track.csv").sort_values(["worker_id", "frame"])
    track = track[(track.frame >= WINDOW[0]) & (track.frame < WINDOW[1])]
    events = pd.read_csv(RAW / run_id / "events.csv")
    resends = events[(events.event == "command") & (events.order == "MoveToMinerals") & (events.carrying == 0)]

    group = track.groupby("worker_id")
    track = track.assign(moved=(group.x.diff().fillna(1) != 0) | (group.y.diff().fillna(1) != 0),
                         next_order=group.order.shift(-1),
                         run=(track.order != group.order.shift()).cumsum())
    rows = []
    for (worker, _), part in track[track.order == "MoveToMinerals"].groupby(["worker_id", "run"]):
        if part.next_order.iloc[-1] not in ARRIVED:
            continue
        still = 0
        for moved in part.moved.iloc[::-1]:
            if moved:
                break
            still += 1
        stop = int(part.frame.iloc[-1]) - still + 1
        # The resend lands latency frames later as one ResetCollision frame, which splits the run.
        sent = resends[(resends.worker == worker) & (resends.frame >= stop - MAX_LEAD) & (resends.frame <= stop)]
        lead = stop - int(sent.frame.iloc[-1]) if len(sent) else None
        rows.append((worker, int(part.patch_id.iloc[0]), stop, still, lead))
    return pd.DataFrame(rows, columns=["worker", "patch_id", "stop_frame", "still", "lead"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    parser.add_argument("--experiment", default="S13")
    args = parser.parse_args()
    limits = thresholds(args.experiment)
    out = REPO / "tools" / "out" / args.experiment.lower()

    runs, _ = load(args.commit, args.experiment)
    runs = runs.assign(income=runs["gathered"] - runs["gathered_2000"]).set_index("variant").sort_index()
    found = {variant: arrivals(run_id) for variant, run_id in runs["run_id"].items()}
    every = pd.concat(found, names=["variant"]).reset_index(level=0)

    table = every.groupby("variant").agg(arrivals=("still", "size"), still_mean=("still", "mean"),
                                         resent_share=("lead", lambda s: s.notna().mean() * 100),
                                         lead_median=("lead", "median"))
    table = table.join(runs[["income", "commands"]])
    table["income_change_percent"] = (table["income"] / table.loc["none", "income"] - 1) * 100
    by_lead = every.dropna(subset=["lead"]).groupby("lead").still.agg(["size", "mean"])

    out.mkdir(parents=True, exist_ok=True)
    table.round(2).to_csv(out / "variants.csv")
    by_lead.round(2).to_csv(out / "by_lead.csv")
    axes = plt.figure(figsize=(7, 4.5)).gca()
    shown = by_lead[by_lead["size"] >= 10]
    axes.bar(shown.index, shown["mean"])
    axes.axhline(table.loc["none", "still_mean"], color="grey", linewidth=0.8, linestyle=":", label="no resend")
    axes.set(xlabel="frames from the resend to the stop", ylabel="frames standing still before mining",
             title=f"{args.experiment}: resend lead against frames lost at the field (5h, 9 probes)")
    axes.legend()
    axes.figure.savefig(out / "lead.png", dpi=150, bbox_inches="tight")

    print(f"matches used: {len(runs)}, with missed deliveries: {(runs['gathered'] != runs['gathered_expected']).sum()}")
    print(table.round(2).to_string())
    print("\nstill frames by real lead (resent arrivals, at least 10)")
    print(by_lead[by_lead["size"] >= 10].round(2).to_string())

    resent = table.drop(index="none")
    best = resent["still_mean"].idxmin()
    cut = table.loc["none", "still_mean"] - resent.loc[best, "still_mean"]
    works = cut >= limits["stillFramesCut"] and resent.loc[best, "income_change_percent"] >= -limits["incomeLossPercent"]
    print(f"\nbest: {best}, still frames cut by {cut:.2f}, income {resent.loc[best, 'income_change_percent']:+.2f}%")
    print(f"resend: {'works' if works else 'does not work'}")


if __name__ == "__main__":
    main()
