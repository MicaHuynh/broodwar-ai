"""How many workers does a base need? The simulations behind docs/decisions/0074-0079 and the first mining post.

Every command needs mine_lab.exe (build.ps1), a folder with the game's .mpq files and the lab maps
(tools/lab_map/make_lab_map.py); none of these are in the repo. Set MINE_LAB and STARCRAFT to their paths.

    python tools/openbw_lab/probe_count.py predict s60-tuned-21 s61-tuned-22 s63-tuned-5h-22 s63-tuned-2h-21
    python tools/openbw_lab/probe_count.py pulled  s60-tuned-21 ...    # how often the game moves a waiting worker
    python tools/openbw_lab/probe_count.py sweep 5h 7h 2h 10h          # find the settings again, 4-15 minutes a base
    python tools/openbw_lab/probe_count.py trips                       # shortest trip per field, Circuit Breaker
    python tools/openbw_lab/probe_count.py astral                      # prediction and count on Astral Balance, slow

predict compares the income with the ceiling measured in the real game (docs/decisions/0033); astral has
no such match, so it uses the simulated income of four workers per field.
Which worker goes to which field is shuffled per run: the seed alone hardly changes a match.

sweep changes one field at a time and stops at settings no single change improves. Where it ends depends on
the steps and their order, so each base repeats the steps that gave its settings (RECIPES). It finds good
settings, not the best ones.
"""

import argparse
import csv
import json
import math
import os
import random
import re
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean, stdev

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "lab_map"))
import make_lab_map as lab  # noqa: E402
import mpq  # noqa: E402

OUT = REPO / "tools" / "out" / "openbw"
PUBLISHED = REPO / "data" / "devblog-01"
CEILING = {"2h": 5345.6, "5h": 5397.2, "7h": 5392.0, "10h": 5389.6}  # minerals per 6000 frames
MEASURE_FROM = 2000
LONG, MIDDLE, SHORT = 62000, 20000, 8000
# How the settings in experiments/ were found, and the file they went into (docs/decisions/0074, 0076, 0078).
RECIPES = {
    "5h": (("back first",), "s63-tuned-5h-22"),
    "7h": (("out first",), "s60-tuned-21"),
    "2h": (("out first", "refine", "refine"), "s63-tuned-2h-21"),
    "10h": (("out first", "refine", "refine"), "s61-tuned-22"),
}
SLOW_TRIP = 155  # frames, docs/decisions/0079
POOL = ThreadPoolExecutor(max(1, (os.cpu_count() or 3) - 2))


class Base:
    """A start position: the scenario file, the fields by distance rank and the places of the workers."""

    def __init__(self, name, scenario, fields, workers):
        self.name, self.fields, self.workers = name, fields, workers
        self.ids = list(fields)
        OUT.mkdir(parents=True, exist_ok=True)
        self.chk = OUT / f"{name}.chk"
        self.chk.write_bytes(scenario)

    def neighbours(self, field, count=4):
        x, y = self.fields[field]
        others = (f for f in self.ids if f != field)
        return sorted(others, key=lambda f: abs(self.fields[f][0] - x) + abs(self.fields[f][1] - y))[:count]

    def run(self, tricks, assignment, seed, frames, track="-", shuffle=True):
        """Minerals per 6000 frames of every field, from frame 2000 on."""
        rng = random.Random(seed)
        assignment, places = assignment[:], self.workers[:]
        if shuffle:
            rng.shuffle(assignment)
            rng.shuffle(places)
        setup = [f"P {field} {x} {y}" for field, (x, y) in self.fields.items()]
        setup += [f"W {100 + i} {places[i][0]} {places[i][1]} {field}" for i, field in enumerate(assignment)]
        with tempfile.TemporaryDirectory() as folder:
            setup_file, trick_file = Path(folder, "setup.txt"), Path(folder, "tricks.txt")
            setup_file.write_text("\n".join(setup))
            trick_file.write_text("\n".join(tricks))
            command = [os.environ["MINE_LAB"], os.environ["STARCRAFT"], self.chk, setup_file, frames, seed, track, trick_file]
            done = subprocess.run([str(part) for part in command], capture_output=True, text=True)
        if done.returncode:
            raise RuntimeError(done.stderr[:500])
        lines = (line.split() for line in done.stdout.splitlines() if line.startswith("field"))
        return {int(field): int(minerals) * 6000 / (frames - MEASURE_FROM) for _, field, minerals in lines}

    def start(self, tricks, assignment, seeds, frames, shuffle=True):
        return [POOL.submit(self.run, tricks, assignment, seed, frames, shuffle=shuffle) for seed in seeds]

    def per_field(self, tricks, assignment, seeds, frames):
        results = [future.result() for future in self.start(tricks, assignment, seeds, frames)]
        return {field: mean(result.get(field, 0) for result in results) for field in self.ids}


def circuit_breaker(clock):
    name = f"CircuitBreaker-lab36r-{clock}.scx"
    scenario = mpq.read_file(Path(os.environ["STARCRAFT"], "Maps", "MicaptLab", name).read_bytes(), mpq.SCENARIO)
    units = lab.read_units(dict(lab.read_sections(scenario))[b"UNIT"])
    probes = [(u[1], u[2]) for u in units if u[3] == lab.PROBE]
    # The ranks come from the bot's own survey, so they mean the same as in the experiment files.
    with open(PUBLISHED / "patches.csv", newline="", encoding="utf-8") as file:
        rows = [row for row in csv.DictReader(file) if row["map"] == name]
    if rows:
        fields = {int(r["dist_rank"]): (int(r["px_x"]), int(r["px_y"])) for r in rows if r["run_id"] == rows[-1]["run_id"]}
        return Base(f"CB{clock}", scenario, dict(sorted(fields.items())), probes)
    raise SystemExit(f"no fields of {name} in {PUBLISHED}")


def astral_balance():
    """Both start positions, with Probes and with SCVs. Fields are ranked by the gap to the main building."""
    source = Path(os.environ["STARCRAFT"], "Maps", "BroodWar", "(2)Astral Balance.scm").read_bytes()
    scenario = mpq.read_file(source, mpq.SCENARIO)
    sections = dict(lab.read_sections(scenario))
    units = lab.read_units(sections[b"UNIT"])
    width, height = struct.unpack("<HH", sections[b"DIM "])
    for terran in (False, True):
        half_width, up, down = (58, 41, 41) if terran else (56, 39, 39)
        for home in lab.start_positions(units):
            fields = []
            for unit in units:
                if unit[3] not in lab.MINERALS or math.dist(unit[1:3], home) > lab.BASE_RADIUS:
                    continue
                x, y = unit[1], unit[2]
                gap_x = max(home[0] - half_width - (x + 31), (x - 32) - (home[0] + half_width), 0)
                gap_y = max(home[1] - up - (y + 15), (y - 16) - (home[1] + down), 0)
                fields.append((math.hypot(gap_x, gap_y), x, y))
            name = f"AB{lab.clock_of(home, (width * 32, height * 32))}{'T' if terran else 'P'}"
            yield Base(name, lab.lab_scenario(scenario, home, 36, 20000, terran),
                       {i: (x, y) for i, (_, x, y) in enumerate(sorted(fields), 1)},
                       lab.probe_positions(home, units, 36))


def experiment(name):
    """Position, tricks and worker assignment of an experiment file."""
    text = (REPO / "experiments" / f"{name}.json").read_text(encoding="utf-8")
    config = json.loads(re.sub(r"(?m)^\s*//.*$", "", text))
    tricks = [f"{field} path {path['via']} {path['pixels']}" for field, path in config["mineralPathByRank"].items()]
    tricks += [f"{field} resend {gap}" for field, gap in config["returnTrick"]["triggerByRank"].items() if gap]
    return next(iter(config["runs"])), tricks, config["patchOrder"], config["workers"]


def predict(names):
    for name in names:
        clock, tricks, order, workers = experiment(name)
        base = circuit_breaker(clock)
        print(f"{name}, % of the real ceiling at {clock}")
        for count in (workers - 1, workers):
            runs = base.start(tricks, base.ids * 2 + order[:count - 2 * len(base.ids)], range(500, 524), LONG)
            percent = [100 * sum(run.result().values()) / CEILING[clock] for run in runs]
            print(f"  {count} workers: mean {mean(percent):.2f}  sd {stdev(percent):.2f}  lowest {min(percent):.2f}  ({len(percent)} runs)", flush=True)


def pulled(names):
    """Counts waiting workers the game sends to another field, with two per field and with the extra ones."""
    for name in names:
        clock, tricks, order, workers = experiment(name)
        base = circuit_breaker(clock)
        extra = order[:workers - 2 * len(base.ids)]
        for added in ([], extra):
            with tempfile.TemporaryDirectory() as folder:
                track = Path(folder, "track.csv")
                base.run(tricks, base.ids * 2 + added, 1, MIDDLE + MEASURE_FROM, track)
                target, moved, busy = {}, 0, {field: set() for field in base.ids}
                with open(track, newline="") as file:
                    for row in csv.DictReader(file):
                        frame, worker = int(row["frame"]), row["worker_id"]
                        own, aim = int(row["patch_id"]), int(row["target_id"])
                        if frame >= MEASURE_FROM:
                            if row["order"] == "MiningMinerals":
                                busy[own].add(frame)
                            x, y = base.fields[own]
                            near = abs(int(row["x"]) - x) < 75 and abs(int(row["y"]) - y) < 60
                            waiting = row["carrying"] == "0" and row["order"] in ("MoveToMinerals", "WaitForMinerals")
                            moved += near and waiting and target.get(worker) == own != aim and aim in base.fields
                        target[worker] = aim
            empty = sum(MIDDLE - len(busy[field]) for field in base.ids if field not in extra)
            print(f"{clock:>3} {18 + len(added)} workers: moved {moved:4}  empty frames at the fields with two workers {empty}", flush=True)


def grid():
    """Ways out (straight, own field ordered again, via a neighbour) and distances for the way back."""
    ways = [None] + [(-1, gap) for gap in range(12, 100, 8)] + [(n, gap) for n in range(4) for gap in range(16, 148, 12)]
    return [(way, back) for way in ways for back in [None, *range(12, 96, 6)]]


def grid_tricks(base, field, option):
    way, back = option
    tricks = []
    if way:
        via = field if way[0] < 0 else base.neighbours(field)[way[0]]
        tricks.append(f"{field} path {via} {way[1]}")
    if back:
        tricks.append(f"{field} resend {back}")
    return tricks


def best_options(base, workers_per_field, seeds, finalists=16):
    """Best option per field: one short run each, then longer runs on other seeds for the finalists."""
    def all_fields(choose):
        return [trick for field in base.ids for trick in grid_tricks(base, field, choose(field))]

    crew = base.ids * workers_per_field
    first = {o: POOL.submit(base.run, all_fields(lambda _: o), crew, seeds[0], SHORT) for o in grid()}
    first = {option: future.result() for option, future in first.items()}
    top = {field: sorted(first, key=lambda o: -first[o][field])[:finalists] for field in base.ids}
    second = [base.start(all_fields(lambda field: top[field][i]), crew, seeds[1:], MIDDLE) for i in range(finalists)]
    second = [[future.result() for future in futures] for futures in second]
    best = {}
    for field in base.ids:
        income, i = max((mean(run[field] for run in runs), -i) for i, runs in enumerate(second))
        best[field] = (grid_tricks(base, field, top[field][-i]), income)
    return best


def shortest_trips(base):
    best = best_options(base, 1, [1, 2])
    trips = {field: round(8 * 6000 / income, 1) for field, (_, income) in best.items()}
    slow = sum(trip > SLOW_TRIP for trip in trips.values())
    print(f"{base.name}: shortest trips {trips}; two per field, three above {SLOW_TRIP} frames = {2 * len(trips) + slow}", flush=True)


def astral():
    for base in astral_balance():
        shortest_trips(base)
        tricks = [trick for best, _ in best_options(base, 2, [1, 2, 3, 4]).values() for trick in best]
        ceiling = sum(base.per_field([], base.ids * 4, range(6), LONG).values())
        for label, used in (("tuned", tricks), ("lock only", [])):
            two = base.per_field(used, base.ids * 2, range(700, 708), 32000)
            order = sorted(base.ids, key=two.get)
            percent = {}
            for extra in range(len(base.ids) + 1):
                income = base.per_field(used, base.ids * 2 + order[:extra], range(800, 812), LONG)
                percent[2 * len(base.ids) + extra] = round(100 * sum(income.values()) / ceiling, 2)
            need = next((count for count, value in percent.items() if value >= 99), None)
            print(f"  {label}: needs {need}  {percent}", flush=True)


class Sweep:
    """Settings for two workers per field, improved one field at a time."""

    def __init__(self, base):
        self.base, self.ways, self.backs = base, {}, {}

    @staticmethod
    def tricks(ways, backs):
        return [f"{f} path {via} {gap}" for f, (via, gap) in ways.items()] + [f"{f} resend {gap}" for f, gap in backs.items()]

    def choose(self, field, options, build, refine):
        """The best option after smoothing over its neighbours, or None when it gains too little over no trick."""
        seeds, frames, gain = (range(1, 9), MIDDLE, 1.004) if refine else (range(1, 5), 14000, 1.005)
        options = [None, *options]
        futures = [self.base.start(build(o), self.base.ids * 2, seeds, frames, shuffle=refine) for o in options]
        income = [mean(future.result()[field] for future in group) for group in futures]
        smooth = [income[0]]
        for i in range(1, len(options)):
            around = [j for j in (i - 1, i, i + 1) if 0 < j < len(options) and options[j][0] == options[i][0]]
            smooth.append(mean(income[j] for j in around))
        i = max(range(len(smooth)), key=smooth.__getitem__)
        return options[i] if smooth[i] > gain * income[0] else None

    @staticmethod
    def put(choices, field, value):
        rest = {f: v for f, v in choices.items() if f != field}
        return rest | ({field: value} if value else {})

    def way_out(self, field, own, gaps, refine=False):
        options = [(field, gap) for gap in own] + [(via, gap) for via in self.base.neighbours(field) for gap in gaps]
        best = self.choose(field, options, lambda o: self.tricks(self.put(self.ways, field, o), self.backs), refine)
        self.ways = self.put(self.ways, field, best)

    def way_back(self, field, gaps, refine=False):
        options = [(0, gap) for gap in gaps]
        best = self.choose(field, options, lambda o: self.tricks(self.ways, self.put(self.backs, field, o and o[1])), refine)
        self.backs = self.put(self.backs, field, best and best[1])

    def step(self, name):
        coarse, back = (16, 32, 48, 64, 80, 96, 112, 140), range(8, 100, 4)
        fields = self.base.ids
        if name == "back first":
            for field in fields:
                self.way_back(field, back)
            for field in fields:
                self.way_out(field, (), coarse)
                self.way_back(field, back)
        elif name == "out first":
            for field in fields:
                self.way_out(field, range(4, 88, 8), coarse)
            for field in fields:
                self.way_back(field, back)
            for field in fields:
                self.way_out(field, range(4, 88, 8), coarse)
        else:
            for field in fields:
                self.way_out(field, range(20, 100, 8), range(24, 152, 12), refine=True)
                self.way_back(field, range(8, 96, 4), refine=True)


def sweep(clock):
    steps, name = RECIPES[clock]
    search = Sweep(circuit_breaker(clock))
    base = search.base
    for step in steps:
        search.step(step)
        tricks = search.tricks(search.ways, search.backs)
        two = base.per_field(tricks, base.ids * 2, range(400, 416), MIDDLE)
        order = sorted(base.ids, key=two.get)
        print(f"{clock} after '{step}': out {dict(sorted(search.ways.items()))} back {dict(sorted(search.backs.items()))}")
        for count in (20, 21, 22, 23):
            runs = base.start(tricks, base.ids * 2 + order[:count - 18], range(500, 524), LONG)
            percent = mean(100 * sum(run.result().values()) / CEILING[clock] for run in runs)
            print(f"  {count} workers: {percent:.2f}% of the ceiling", flush=True)
    _, used, used_order, workers = experiment(name)
    extra = workers - 2 * len(base.ids)
    print(f"  same settings as {name}: {'yes' if set(used) == set(tricks) else 'NO'},"
          f" same third workers: {'yes' if set(used_order[:extra]) == set(order[:extra]) else 'NO'}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("predict", "pulled", "sweep", "trips", "astral"))
    parser.add_argument("names", nargs="*", help="experiment files, or start positions for sweep")
    args = parser.parse_args()
    for variable in ("MINE_LAB", "STARCRAFT"):
        if variable not in os.environ:
            parser.error(f"set {variable}, see --help")
    if args.command == "predict":
        predict(args.names)
    elif args.command == "pulled":
        pulled(args.names)
    elif args.command == "sweep":
        for clock in args.names:
            sweep(clock)
    elif args.command == "trips":
        for clock in CEILING:
            shortest_trips(circuit_breaker(clock))
    else:
        astral()


if __name__ == "__main__":
    main()
