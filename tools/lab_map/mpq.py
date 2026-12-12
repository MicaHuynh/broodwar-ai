"""The small part of the MPQ format needed for StarCraft maps: list and write entries."""

import struct

from explode import explode

SCENARIO = "staredit\\scenario.chk"

HASH_OFFSET, HASH_NAME_A, HASH_NAME_B, HASH_KEY = 0, 1, 2, 3
FLAG_EXISTS = 0x80000000
FLAG_IMPLODE = 0x00000100
FLAG_COMPRESS = 0x00000200
FLAG_ENCRYPTED = 0x00010000
FLAG_FIX_KEY = 0x00020000
COMPRESSION_PKWARE = 0x08
EMPTY = 0xFFFFFFFF


def _crypt_table():
    table = [0] * 0x500
    seed = 0x00100001
    for index in range(0x100):
        for step in range(5):
            seed = (seed * 125 + 3) % 0x2AAAAB
            high = (seed & 0xFFFF) << 16
            seed = (seed * 125 + 3) % 0x2AAAAB
            table[index + step * 0x100] = high | (seed & 0xFFFF)
    return table


CRYPT = _crypt_table()


def hash_string(name, kind):
    seed1, seed2 = 0x7FED7FED, 0xEEEEEEEE
    for char in name.upper().encode("latin1"):
        seed1 = (CRYPT[kind * 0x100 + char] ^ (seed1 + seed2)) & 0xFFFFFFFF
        seed2 = (char + seed1 + seed2 + (seed2 << 5) + 3) & 0xFFFFFFFF
    return seed1


def _cipher(data, key, decrypt):
    seed = 0xEEEEEEEE
    words = list(struct.unpack(f"<{len(data) // 4}I", data))
    for i, word in enumerate(words):
        seed = (seed + CRYPT[0x400 + (key & 0xFF)]) & 0xFFFFFFFF
        result = (word ^ (key + seed)) & 0xFFFFFFFF
        key = ((((~key << 0x15) + 0x11111111) | (key >> 0x0B))) & 0xFFFFFFFF
        plain = result if decrypt else word
        seed = (plain + seed + (seed << 5) + 3) & 0xFFFFFFFF
        words[i] = result
    return struct.pack(f"<{len(words)}I", *words)


def read_tables(data):
    """Returns (hash entries, block entries) of an archive starting at offset 0."""
    magic, _, _, _, _, hash_pos, block_pos, hashes, blocks = struct.unpack_from("<4sIIHHIIII", data)
    if magic != b"MPQ\x1a":
        raise ValueError("not an MPQ archive")
    hash_data = _cipher(data[hash_pos:hash_pos + hashes * 16], hash_string("(hash table)", HASH_KEY), True)
    block_data = _cipher(data[block_pos:block_pos + blocks * 16], hash_string("(block table)", HASH_KEY), True)
    return (
        [struct.unpack_from("<IIHHI", hash_data, i * 16) for i in range(hashes)],
        [struct.unpack_from("<IIII", block_data, i * 16) for i in range(blocks)],
    )


def read_file(data, name):
    """Reads an entry whose sectors are PKWARE compressed and possibly encrypted."""
    hashes, blocks = read_tables(data)
    wanted = (hash_string(name, HASH_NAME_A), hash_string(name, HASH_NAME_B))
    block = next((h[4] for h in hashes if h[:2] == wanted and h[4] < len(blocks)), None)
    if block is None:
        raise KeyError(name)

    position, packed_size, size, flags = blocks[block]
    packed = data[position:position + packed_size]
    if not flags & (FLAG_IMPLODE | FLAG_COMPRESS):
        return packed[:size]

    sector_size = 512 << struct.unpack_from("<H", data, 14)[0]
    sectors = (size + sector_size - 1) // sector_size
    key = hash_string(name.split("\\")[-1], HASH_KEY)
    if flags & FLAG_FIX_KEY:
        key = ((key + position) ^ size) & 0xFFFFFFFF
    encrypted = bool(flags & FLAG_ENCRYPTED)

    table = packed[:(sectors + 1) * 4]
    if encrypted:
        table = _cipher(table, key - 1, True)
    offsets = struct.unpack(f"<{sectors + 1}I", table)

    out = bytearray()
    for i in range(sectors):
        sector = packed[offsets[i]:offsets[i + 1]]
        expected = min(sector_size, size - len(out))
        if encrypted:
            whole = len(sector) // 4 * 4
            sector = _cipher(sector[:whole], key + i, True) + sector[whole:]
        if len(sector) < expected:
            sector = _decompress(sector, flags)
        out += sector
    if len(out) != size:
        raise ValueError(f"{name}: got {len(out)} of {size} bytes")
    return bytes(out)


def _decompress(sector, flags):
    if flags & FLAG_IMPLODE:
        return explode(sector)
    if sector[0] != COMPRESSION_PKWARE:
        raise ValueError(f"unsupported compression 0x{sector[0]:02x}")
    return explode(sector[1:])


def write_archive(name, content):
    """An archive holding one file, stored without compression or encryption."""
    header_size, hash_count = 32, 16
    block_pos_of_file = header_size
    hash_pos = block_pos_of_file + len(content)
    block_pos = hash_pos + hash_count * 16

    entries = [struct.pack("<IIHHI", EMPTY, EMPTY, 0xFFFF, 0xFFFF, EMPTY)] * hash_count
    slot = hash_string(name, HASH_OFFSET) % hash_count
    entries[slot] = struct.pack("<IIHHI", hash_string(name, HASH_NAME_A), hash_string(name, HASH_NAME_B), 0, 0, 0)
    block = struct.pack("<IIII", block_pos_of_file, len(content), len(content), FLAG_EXISTS)

    header = struct.pack(
        "<4sIIHHIIII", b"MPQ\x1a", header_size, block_pos + len(block), 0, 3, hash_pos, block_pos, hash_count, 1
    )
    return (
        header
        + content
        + _cipher(b"".join(entries), hash_string("(hash table)", HASH_KEY), False)
        + _cipher(block, hash_string("(block table)", HASH_KEY), False)
    )
