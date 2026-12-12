"""PKWARE DCL "explode" decompression, after Mark Adler's blast.c."""

# Code lengths of the three fixed Huffman codes: low 4 bits = length, high 4 bits = repeats - 1.
LITERAL_LENGTHS = [
    11, 124, 8, 7, 28, 7, 188, 13, 76, 4, 10, 8, 12, 10, 12, 10, 8, 23, 8,
    9, 7, 6, 7, 8, 7, 6, 55, 8, 23, 24, 12, 11, 7, 9, 11, 12, 6, 7, 22, 5,
    7, 24, 6, 11, 9, 6, 7, 22, 7, 11, 38, 7, 9, 8, 25, 11, 8, 11, 9, 12,
    8, 12, 5, 38, 5, 38, 5, 11, 7, 5, 6, 21, 6, 10, 53, 8, 7, 24, 10, 27,
    44, 253, 253, 253, 252, 252, 252, 13, 12, 45, 12, 45, 12, 61, 12, 45,
    44, 173,
]
LENGTH_LENGTHS = [2, 35, 36, 53, 38, 23]
DISTANCE_LENGTHS = [2, 20, 53, 230, 247, 151, 248]
LENGTH_BASE = [3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264]
LENGTH_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8]
END_LENGTH = 519
MAX_BITS = 13


def _huffman(compact):
    lengths = [byte & 15 for byte in compact for _ in range((byte >> 4) + 1)]
    counts = [lengths.count(n) if n else 0 for n in range(MAX_BITS + 1)]
    symbols = [s for n in range(1, MAX_BITS + 1) for s, length in enumerate(lengths) if length == n]
    return counts, symbols


LITERALS = _huffman(LITERAL_LENGTHS)
LENGTHS = _huffman(LENGTH_LENGTHS)
DISTANCES = _huffman(DISTANCE_LENGTHS)


class _Bits:
    def __init__(self, data):
        self.data, self.position = data, 0

    def take(self, count):
        value = 0
        for i in range(count):
            byte = self.data[self.position >> 3]
            value |= ((byte >> (self.position & 7)) & 1) << i
            self.position += 1
        return value

    def decode(self, code_table):
        counts, symbols = code_table
        code = first = index = 0
        for length in range(1, MAX_BITS + 1):
            code |= self.take(1) ^ 1  # codes are stored inverted
            count = counts[length]
            if code < first + count:
                return symbols[index + code - first]
            index += count
            first = (first + count) << 1
            code <<= 1
        raise ValueError("bad Huffman code")


def explode(data):
    bits = _Bits(data)
    coded_literals, dictionary_bits = bits.take(8), bits.take(8)
    if coded_literals > 1 or not 4 <= dictionary_bits <= 6:
        raise ValueError("not PKWARE compressed data")

    out = bytearray()
    while True:
        if not bits.take(1):
            out.append(bits.decode(LITERALS) if coded_literals else bits.take(8))
            continue

        symbol = bits.decode(LENGTHS)
        length = LENGTH_BASE[symbol] + bits.take(LENGTH_EXTRA[symbol])
        if length == END_LENGTH:
            return bytes(out)

        shift = 2 if length == 2 else dictionary_bits
        distance = (bits.decode(DISTANCES) << shift) + bits.take(shift) + 1
        if distance > len(out):
            raise ValueError("distance points before the start")
        for _ in range(length):
            out.append(out[-distance])
