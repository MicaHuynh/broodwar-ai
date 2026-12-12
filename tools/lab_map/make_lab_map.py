"""Turns a melee map into mining test maps: one per start position, no opponent, no supply block.

Use Map Settings only. The human player starts with a Nexus, four probes, 50 minerals and
three Pylons; the computer player owns only a Supply Depot in the opposite corner and runs no
AI script. Terrain and resources are those of the source map.

    uv run --project tools python tools/lab_map/make_lab_map.py <source.scx> <output folder>

The generated maps are game data: keep them out of the repository.
"""

import math
import struct
import sys
from pathlib import Path

import mpq

UNIT_FORMAT = "<IHHHHHHBBBBIHHII"
UNIT_SIZE = struct.calcsize(UNIT_FORMAT)
NEXUS, PROBE, PYLON, SUPPLY_DEPOT, START_LOCATION = 154, 64, 156, 109, 214
MINERALS = (176, 177, 178)

OWNER_INACTIVE, OWNER_COMPUTER, OWNER_HUMAN = 0, 5, 6
RACE_TERRAN, RACE_PROTOSS, RACE_INACTIVE = 1, 2, 7
VALID_OWNER_HP_SHIELDS = 0x07

STARTING_MINERALS = 50
ALL_PLAYERS_GROUP, CURRENT_PLAYER_GROUP = 17, 13
CONDITION_ALWAYS, ACTION_SET_RESOURCES, MODIFIER_SET_TO, RESOURCE_ORE = 22, 26, 7, 0

PROBE_OFFSETS = [(-48, 64), (-16, 64), (16, 64), (48, 64)]
# (distance away from the minerals, sideways), in tiles
PYLON_OFFSETS = [(7, -3), (7, 3), (9, 0)]
BASE_RADIUS = 12 * 32
TILE = 32


def read_sections(chk):
    sections, position = [], 0
    while position + 8 <= len(chk):
        name, size = struct.unpack_from("<4si", chk, position)
        sections.append((name, chk[position + 8 : position + 8 + max(size, 0)]))
        position += 8 + max(size, 0)
    return sections


def write_sections(sections):
    return b"".join(struct.pack("<4si", name, len(body)) + body for name, body in sections)


def read_units(body):
    return [list(struct.unpack_from(UNIT_FORMAT, body, i)) for i in range(0, len(body), UNIT_SIZE)]


def new_unit(serial, unit_type, owner, x, y):
    return [serial, x, y, unit_type, 0, 0, VALID_OWNER_HP_SHIELDS, owner, 100, 100, 0, 0, 0, 0, 0, 0]


def start_positions(units):
    return sorted((u[1], u[2]) for u in units if u[3] == START_LOCATION)


def clock_of(position, map_pixels):
    """'2h', '5h', ... seen from the map centre, clockwise from 12h."""
    dx, dy = position[0] - map_pixels[0] / 2, position[1] - map_pixels[1] / 2
    hours = round(math.degrees(math.atan2(dx, -dy)) % 360 / 30) or 12
    return f"{hours}h"


def pylon_positions(home, units):
    minerals = [u for u in units if u[3] in MINERALS and math.dist((u[1], u[2]), home) <= BASE_RADIUS]
    center = (sum(u[1] for u in minerals) / len(minerals), sum(u[2] for u in minerals) / len(minerals))
    length = math.dist(home, center)
    away = ((home[0] - center[0]) / length, (home[1] - center[1]) / length)
    side = (-away[1], away[0])
    for distance, sideways in PYLON_OFFSETS:
        x = home[0] + TILE * (away[0] * distance + side[0] * sideways)
        y = home[1] + TILE * (away[1] * distance + side[1] * sideways)
        # A Pylon covers 2x2 tiles, so its centre sits on a tile corner.
        yield round(x / TILE) * TILE, round(y / TILE) * TILE


def build_units(source_units, home):
    others = [p for p in start_positions(source_units) if p != home]
    opposite = max(others, key=lambda p: math.dist(p, home))
    owners = {home: 0, opposite: 1}
    owners.update({p: 2 + i for i, p in enumerate(p for p in others if p != opposite)})

    units = [list(u) for u in source_units]
    for unit in units:
        if unit[3] == START_LOCATION:
            unit[7] = owners[(unit[1], unit[2])]

    serial = max(u[0] for u in units) + 1
    added = [(NEXUS, 0, home)]
    added += [(PROBE, 0, (home[0] + dx, home[1] + dy)) for dx, dy in PROBE_OFFSETS]
    added += [(PYLON, 0, p) for p in pylon_positions(home, source_units)]
    # BWAPI ignores a player without units, and BWAPI.NET crashes when there is no enemy at all.
    added.append((SUPPLY_DEPOT, 1, opposite))
    units += [new_unit(serial + i, kind, owner, x, y) for i, (kind, owner, (x, y)) in enumerate(added)]
    return b"".join(struct.pack(UNIT_FORMAT, *u) for u in units)


def starting_minerals_trigger():
    conditions = bytearray(16 * 20)
    conditions[15] = CONDITION_ALWAYS
    actions = bytearray(64 * 32)
    struct.pack_into(
        "<IIIIIIHBBB", actions, 0,
        0, 0, 0, 0, CURRENT_PLAYER_GROUP, STARTING_MINERALS, RESOURCE_ORE, ACTION_SET_RESOURCES, MODIFIER_SET_TO, 0,
    )
    execution = bytearray(32)
    execution[4 + ALL_PLAYERS_GROUP] = 1
    return bytes(conditions + actions + execution)


def lab_scenario(chk, home):
    sections = read_sections(chk)
    bodies = dict(sections)
    units = read_units(bodies[b"UNIT"])

    owners = bytearray(bodies[b"OWNR"])
    owners[:8] = [OWNER_HUMAN, OWNER_COMPUTER] + [OWNER_INACTIVE] * 6
    sides = bytearray(bodies[b"SIDE"])
    sides[:4] = [RACE_PROTOSS, RACE_TERRAN, RACE_INACTIVE, RACE_INACTIVE]
    forces = bytearray(bodies[b"FORC"])
    forces[:8] = [0, 1, 0, 0, 0, 0, 0, 0]
    forces[16:20] = [0, 0, 0, 0]  # no random start locations, no alliances

    replaced = {
        b"UNIT": build_units(units, home),
        b"OWNR": bytes(owners),
        b"SIDE": bytes(sides),
        b"FORC": bytes(forces),
        b"TRIG": starting_minerals_trigger(),
    }
    if b"IOWN" in bodies:
        replaced[b"IOWN"] = bytes(owners)
    return write_sections([(name, replaced.get(name, body)) for name, body in sections])


def main(source, folder):
    chk = mpq.read_file(Path(source).read_bytes(), mpq.SCENARIO)
    bodies = dict(read_sections(chk))
    width, height = struct.unpack("<HH", bodies[b"DIM "])
    base_name = Path(source).stem.split(")")[-1].replace(" ", "")

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for home in start_positions(read_units(bodies[b"UNIT"])):
        clock = clock_of(home, (width * TILE, height * TILE))
        target = folder / f"{base_name}-lab-{clock}.scx"
        archive = mpq.write_archive(mpq.SCENARIO, lab_scenario(chk, home))
        target.write_bytes(archive)
        print(f"wrote {target.name}: start {home}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
