# Sliding 15-Puzzle Blitz: Fastest Solver

[![make.fun · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/yovmiar19/sliding-15-puzzle-blitz-solver/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/yovmiar19/sliding-15-puzzle-blitz-solver/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

Exact solver for the 4x4 sliding 15-puzzle: given 1-14 boards in the
input file, it writes the minimum number of single-tile slides for each.

## Method

A* graph search with a bucket priority queue (by `f = g + h`, largest
`g` first inside a bucket, reopening on a better `g`), guided by the
maximum of three additive disjoint pattern-database bounds. Each bound
partitions the tiles into three disjoint groups of five; `table.txt`
holds, per group and per placement of its tiles, a precomputed lower
bound on that group's tile moves beyond Manhattan distance (0-1 BFS
over the group tiles plus the blank, minimised over the blank's start
cell, stored halved and nibble-packed, zlib-compressed and base64
encoded as text). The bound is admissible, so the first time the solved
board is popped its `g` is proven minimal.

Run: `python3 main.py` reads the single file in `/input` and writes
`/output/<id>.out`; without `/input` it reads stdin and writes stdout.
