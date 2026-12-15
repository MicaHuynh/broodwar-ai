"""Sweep the distance at which each field's workers order the return again, in OpenBW (docs/decisions/0070).

Every field gets its own curve while the other fields use 45 px; the best distance of the curve
smoothed over three points is kept. Prints the curves' best, then the totals over frames 2000-8000 for
the lock alone, 45 px everywhere and the distances per field, on seeds the sweep did not use.

Usage: python tools/openbw_lab/sweep_return.py <mine_lab.exe> <mpq folder> <scenario.chk> <setup.txt>
"""

import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

COMMON = 45
DISTANCES = list(range(8, 100, 2))
SWEEP_SEEDS, CHECK_SEEDS = range(1, 4), range(11, 19)


def run(tricks: list[str], seed: int, frames: int) -> dict[int, int]:
    """Minerals per field id from frame 2000 on."""
    handle, path = tempfile.mkstemp()
    with os.fdopen(handle, "w") as f:
        f.write("\n".join(tricks))
    try:
        exe, data, chk, setup = sys.argv[1:5]
        done = subprocess.run([exe, data, chk, setup, str(frames), str(seed), "-", path],
                              capture_output=True, text=True, check=True)
    finally:
        os.remove(path)
    rows = (line.split() for line in done.stdout.splitlines() if line.startswith("field"))
    return {int(field): int(minerals) for _, field, minerals in rows}


def resend(distances: dict[int, int]) -> list[str]:
    return [f"{field} resend {d}" for field, d in distances.items()]


def main() -> None:
    with open(sys.argv[4]) as f:
        fields = [int(line.split()[1]) for line in f if line.startswith("P")]
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as pool:
        def average(tricks: list[str], seeds: range, frames: int) -> dict[int, float]:
            runs = list(pool.map(lambda s: run(tricks, s, frames), seeds))
            return {f: mean(r[f] for r in runs) for f in fields}

        common = {f: COMMON for f in fields}
        best = {}
        for field in fields:
            curve = [average(resend(common | {field: d}), SWEEP_SEEDS, 14000)[field] for d in DISTANCES]
            smooth = [mean(curve[max(0, i - 1):i + 2]) for i in range(len(curve))]
            best[field] = DISTANCES[smooth.index(max(smooth))]
            print(f"field {field}: {best[field]} px")
        for name, tricks in (("lock", []), (f"{COMMON} px", resend(common)), ("per field", resend(best))):
            print(name, round(sum(average(tricks, CHECK_SEEDS, 8000).values())))


if __name__ == "__main__":
    main()
