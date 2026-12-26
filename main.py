"""Exact fastest solver for the 4x4 sliding 15-puzzle.

Method: A* graph search (bucket priority queue by f = g + h, largest g
first inside a bucket, reopening when a better g is found) guided by an
admissible heuristic: the maximum of three additive disjoint pattern
database bounds.

Each bound partitions the 15 tiles into three disjoint groups of five.
For one group, table.txt stores, for every placement of the group's five
tiles, T(positions) - manhattan_group(positions), halved and packed two
entries per byte.  T is the minimum, over the blank's starting cell, of
the fewest moves of that group's tiles that bring them home (moves of
other tiles are free), computed beforehand by 0-1 BFS over the group
tiles plus the blank.  In any solution the moves of one group's tiles
number at least T for that group, and the three groups partition all
moves, so manhattan_total + sum of the three table deltas never exceeds
the true optimum.  The maximum of the three partitions is therefore
admissible, and A* returning the goal when it is popped from the
smallest-f bucket proves the answer is the minimum number of moves.

Input: the single file in /input, holding 1-14 boards of 4 lines each.
Output: /output/<same id>.out, one minimum-move integer per board.
Without /input it falls back to stdin -> stdout for local testing.
"""

import base64
import os
import sys
import zlib
from operator import itemgetter

_BY_G = itemgetter(0)

# Three partitions of the tiles into disjoint groups of five.
PARTITIONS = (
    ((1, 2, 3, 4, 7), (5, 6, 9, 10, 13), (8, 11, 12, 14, 15)),
    ((1, 5, 9, 13, 14), (2, 3, 6, 7, 10), (4, 8, 11, 12, 15)),
    ((1, 2, 3, 4, 6), (5, 7, 8, 9, 10), (11, 12, 13, 14, 15)),
)
TABLE_SIZE = 524288  # bytes per group table (two 4-bit entries per byte)

# Neighbour cells of each cell.
NEIGH = []
for _c in range(16):
    _r, _col = divmod(_c, 4)
    _ns = []
    if _r > 0:
        _ns.append(_c - 4)
    if _r < 3:
        _ns.append(_c + 4)
    if _col > 0:
        _ns.append(_c - 1)
    if _col < 3:
        _ns.append(_c + 1)
    NEIGH.append(tuple(_ns))
NEIGH = tuple(NEIGH)

# MANH[tile * 16 + cell]: Manhattan distance of tile from its home cell.
MANH = [0] * 256
for _t in range(1, 16):
    for _p in range(16):
        MANH[_t * 16 + _p] = abs((_t - 1) // 4 - _p // 4) + abs((_t - 1) % 4 - _p % 4)

# DM[tile * 256 + from_cell * 16 + to_cell]: Manhattan change of a slide.
DM = [0] * 4096
for _t in range(16):
    for _a in range(16):
        for _b in range(16):
            DM[_t * 256 + _a * 16 + _b] = MANH[_t * 16 + _b] - MANH[_t * 16 + _a]

# Neighbour cells with their packed-board shift precomputed.
NEIGH2 = [tuple((c, c << 2) for c in NEIGH[b]) for b in range(16)]


def load_tables():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "table.txt"), "rb") as fh:
        raw = zlib.decompress(base64.b64decode(fh.read()))
    return [raw[i * TABLE_SIZE:(i + 1) * TABLE_SIZE] for i in range(9)]


def build_tile_info(tables):
    """Per tile, the three partitions' lookup data flattened into one tuple:
    (table, index shift, group shift, contrib shift) x 3.

    A partition state packs the five tile positions of each group into
    20 bits (4 bits per tile, groups at shifts 0/20/40).  The heuristic
    contribution of each group (its table delta) is packed 5 bits per
    group so a move only needs the moved tile's group lookup.
    """
    per_partition = []
    for pi, partition in enumerate(PARTITIONS):
        info = [None] * 16
        for gi, group in enumerate(partition):
            table = tables[pi * 3 + gi]
            for i, tile in enumerate(group):
                info[tile] = (table, 20 * gi + 4 * i, 20 * gi, 5 * gi)
        per_partition.append(info)
    combined = [None] * 16
    for tile in range(1, 16):
        combined[tile] = (per_partition[0][tile] + per_partition[1][tile]
                          + per_partition[2][tile])
    return per_partition, combined


def initial_state(board, infos, tables):
    """Return (packed board, blank, [(index, h, contrib pack)] per partition)."""
    packed = 0
    blank = 0
    manh = 0
    for cell, tile in enumerate(board):
        packed |= tile << (4 * cell)
        if tile:
            manh += MANH[tile * 16 + cell]
        else:
            blank = cell
    states = []
    for pi, info in enumerate(infos):
        idx = 0
        for cell, tile in enumerate(board):
            if tile:
                idx |= cell << info[tile][1]
        delta = 0
        cpack = 0
        for gi in range(3):
            group_idx = (idx >> (20 * gi)) & 0xFFFFF
            table = tables[pi * 3 + gi]
            contrib = ((table[group_idx >> 1] >> ((group_idx & 1) << 2)) & 15) << 1
            delta += contrib
            cpack |= contrib << (5 * gi)
        states.append((idx, manh + delta, cpack))
    return packed, blank, states


def solve(board, infos, combined, tables):
    packed, blank, states = initial_state(board, infos, tables)
    (idx1, h1, cpack1), (idx2, h2, cpack2), (idx3, h3, cpack3) = states
    h = h1
    if h2 > h:
        h = h2
    if h3 > h:
        h = h3
    if h == 0:
        return 0
    best = {packed: 0}
    best_get = best.get
    buckets = [[] for _ in range(200)]
    buckets[h].append(
        (0, packed, blank, idx1, h1, cpack1, idx2, h2, cpack2, idx3, h3, cpack3)
    )
    f = h
    while True:
        bucket = buckets[f]
        while not bucket:
            f += 1
            bucket = buckets[f]
            bucket.sort(key=_BY_G)
        (g, packed, blank, idx1, h1, cpack1,
         idx2, h2, cpack2, idx3, h3, cpack3) = bucket.pop()
        if best_get(packed, -1) < g:
            continue  # stale entry; a better g was found later
        if h1 == 0:
            return g
        ng = g + 1
        bsh = blank << 2
        for cell, cellsh in NEIGH2[blank]:
            tile = (packed >> cellsh) & 15
            npacked = packed + (tile << bsh) - (tile << cellsh)
            if best_get(npacked, 99) <= ng:
                continue
            dm = DM[tile * 256 + cell * 16 + blank]
            bc = blank - cell
            (tab1, sh1, gsh1, csh1, tab2, sh2, gsh2, csh2,
             tab3, sh3, gsh3, csh3) = combined[tile]
            nidx1 = idx1 + (bc << sh1)
            ig = (nidx1 >> gsh1) & 0xFFFFF
            dc1 = (((tab1[ig >> 1] >> ((ig & 1) << 2)) & 15) << 1) - ((cpack1 >> csh1) & 31)
            nh1 = h1 + dm + dc1
            nidx2 = idx2 + (bc << sh2)
            ig = (nidx2 >> gsh2) & 0xFFFFF
            dc2 = (((tab2[ig >> 1] >> ((ig & 1) << 2)) & 15) << 1) - ((cpack2 >> csh2) & 31)
            nh2 = h2 + dm + dc2
            nidx3 = idx3 + (bc << sh3)
            ig = (nidx3 >> gsh3) & 0xFFFFF
            dc3 = (((tab3[ig >> 1] >> ((ig & 1) << 2)) & 15) << 1) - ((cpack3 >> csh3) & 31)
            nh3 = h3 + dm + dc3
            nh = nh1
            if nh2 > nh:
                nh = nh2
            if nh3 > nh:
                nh = nh3
            best[npacked] = ng
            nf = ng + nh
            buckets[nf].append(
                (ng, npacked, cell, nidx1, nh1, cpack1 + (dc1 << csh1),
                 nidx2, nh2, cpack2 + (dc2 << csh2),
                 nidx3, nh3, cpack3 + (dc3 << csh3))
            )
            if nf < f:
                f = nf


def main():
    tables = load_tables()
    infos, combined = build_tile_info(tables)
    if os.path.isdir("/input"):
        names = os.listdir("/input")
        name = names[0]
        with open(os.path.join("/input", name), "rb") as fh:
            data = fh.read()
        out_path = os.path.join("/output", name.rsplit(".", 1)[0] + ".out")
    else:
        data = sys.stdin.buffer.read()
        out_path = None
    nums = list(map(int, data.split()))
    answers = []
    for i in range(0, len(nums), 16):
        answers.append(str(solve(nums[i:i + 16], infos, combined, tables)))
    text = "\n".join(answers) + "\n"
    if out_path is None:
        sys.stdout.write(text)
    else:
        with open(out_path, "w") as fh:
            fh.write(text)


if __name__ == "__main__":
    main()
