"""S19: the ceiling over 60000 frames, 36 probes on fields of 20000 minerals, lock only.

    uv run --project tools python tools/analyze_s19.py

docs/decisions/0033. Reads data/raw/ only and writes to tools/out/s19/. The long income is the
minerals gathered from frame 2000 to 62000, divided by 10 to compare with the old ceiling over
frames 2000 to 8000. Each 6000 frame window is also counted from trips.csv (8 minerals a trip),
to show how much one short window varies within the same match.
"""

import pandas as pd

from analyze_e0 import RAW, REPO

OLD_CEILING = {"2h": 5370, "5h": 5356, "7h": 5368, "10h": 5364}
WINDOW, START, END = 6000, 2000, 62000
MINERALS_PER_TRIP = 8
SAME_WITHIN_PERCENT = 1.0


def matches():
    for folder in sorted(RAW.iterdir()):
        if not (folder / "runs.csv").exists():
            continue
        run = pd.read_csv(folder / "runs.csv").iloc[0]
        if run["experiment"] == "S19" and run["complete"] == 1:
            yield run, pd.read_csv(folder / "trips.csv")


def main():
    out = REPO / "tools" / "out" / "s19"
    out.mkdir(parents=True, exist_ok=True)
    rows, windows = [], []
    for run, trips in matches():
        position = run["start_clock"]
        long = (run["gathered"] - run["gathered_2000"]) / ((END - START) / WINDOW)
        ends = trips["end_frame"]
        counts = [int(((ends > s) & (ends <= s + WINDOW)).sum()) * MINERALS_PER_TRIP for s in range(START, END, WINDOW)]
        windows += [(f"{position} {run['run_id']}", i, c) for i, c in enumerate(counts)]
        old = OLD_CEILING[position]
        rows.append(dict(position=position, run_id=run["run_id"], missed=int(run["gathered"] != run["gathered_expected"]),
                         long_per_6000=round(long, 1), old_ceiling=old, diff_percent=round((long / old - 1) * 100, 2),
                         window_min=min(counts), window_max=max(counts),
                         window_sd_percent=round(pd.Series(counts).std() / long * 100, 2)))
    table = pd.DataFrame(rows).set_index("position").loc[["2h", "5h", "7h", "10h"]]
    ceiling = table.groupby(level=0, sort=False)["long_per_6000"].mean().round(1)
    table["old_ceiling_right"] = table["diff_percent"].abs() < SAME_WITHIN_PERCENT
    table.to_csv(out / "ceiling.csv")
    pd.DataFrame(windows, columns=["match", "window", "minerals"]).to_csv(out / "windows.csv", index=False)
    print(table.to_string())
    print("\nnew ceiling per position (mean of its long matches):", ceiling.to_dict())
    ceiling.to_csv(out / "new_ceiling.csv")
    print("\nminerals in each 6000 frame window:")
    print(pd.DataFrame(windows, columns=["match", "window", "minerals"]).pivot(index="window", columns="match", values="minerals").to_string())


if __name__ == "__main__":
    main()
