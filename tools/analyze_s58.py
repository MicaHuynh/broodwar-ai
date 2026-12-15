"""S58: the best algorithm of the CIG 2017 paper against ours in the same build-up (docs/decisions/0072).

    uv run --project tools python tools/analyze_s58.py --commit <bot of S58>

Reads data/raw/ only and writes tools/out/s58/ (runs.csv, gathered.png). Checks the thresholds of 0072.
"""

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from analyze_e0 import REPO
from analyze_s4 import load
from analyze_s42 import SEED, bootstrap_ci

ORDER = ["lock", "coop", "coop-return", "tuned"]
LABELS = ["mineral lock", "paper's best", "paper's best\n+ our return trick", "ours"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", required=True, help="git hash of the bot that ran the matches")
    args = parser.parse_args()

    runs, _ = load(args.commit, "S58")
    out = REPO / "tools" / "out" / "s58"
    out.mkdir(parents=True, exist_ok=True)
    runs.to_csv(out / "runs.csv", index=False)

    rng = np.random.default_rng(SEED)
    mean, ci = {}, {}
    for variant in ORDER:
        group = runs[runs["variant"] == variant]
        values = group["gathered"].to_numpy(dtype=float)
        mean[variant], ci[variant] = values.mean(), bootstrap_ci(values, rng)
        mismatch = int((group["gathered"] != group["gathered_expected"]).sum())
        print(f"{variant:12s} n {len(values)}  2000: {group['gathered_2000'].mean():.0f}  4000: {group['gathered_4000'].mean():.0f}"
              f"  8000: {values.mean():.0f} sd {values.std(ddof=1):.0f} CI {ci[variant][0]:.0f}-{ci[variant][1]:.0f}"
              f" range {values.min():.0f}-{values.max():.0f}  commands {group['commands'].mean():.0f}  mismatches {mismatch}")

    for name, better, base, low, high in (
        ("ours better than the paper's best", "tuned", "coop", 1.0, None),
        ("return trick adds to the paper's best", "coop-return", "coop", 1.0, None),
        ("paper replicated", "coop", "lock", 1.5, 3.0),
        ("ours over the lock", "tuned", "lock", 0.0, None),
    ):
        gain = 100 * (mean[better] / mean[base] - 1)
        apart = ci[better][0] > ci[base][1]
        met = apart and gain >= low and (high is None or gain <= high)
        print(f"{name}: {gain:+.2f}%, intervals {'apart' if apart else 'overlap'} -> {'confirmed' if met else 'not confirmed'}")

    fig, ax = plt.subplots(figsize=(7, 4))
    for i, variant in enumerate(ORDER):
        values = runs.loc[runs["variant"] == variant, "gathered"]
        ax.scatter(i + rng.uniform(-0.12, 0.12, len(values)), values, s=14, alpha=0.5, color="tab:blue")
        ax.errorbar(i, mean[variant], yerr=[[mean[variant] - ci[variant][0]], [ci[variant][1] - mean[variant]]],
                    fmt="o", color="black", capsize=4)
    ax.set_xticks(range(len(ORDER)), LABELS)
    ax.set_ylabel("minerals gathered at frame 8000")
    ax.set_title("SCV build-up, Astral Balance 2h: each match, mean and 95% CI")
    fig.tight_layout()
    fig.savefig(out / "gathered.png", dpi=120)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
