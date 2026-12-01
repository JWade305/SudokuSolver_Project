"""Make a reproducible set of 16x16 puzzles with exactly one solution each.

    python3 make_16x16.py                 # 50 puzzles, seed 2026 -> data/16x16_sample_50.txt
    python3 make_16x16.py --n 20 --seed 7

How: start from a valid full 16x16 grid (a fixed pattern), shuffle it in ways
that keep it valid (rows inside a band, bands, columns inside a stack, stacks,
digit labels, transpose), then visit the cells in random order and remove each
clue if the puzzle still has exactly one solution. Uniqueness is checked with
PropagationSolverFinal.count_solutions; a check that takes longer than
--check-seconds keeps the clue, so generation never stalls.
"""

import argparse
import os
import random
import time

import PropagationSolverFinal as prop


def full_grid(box, rng):
    size = box * box
    def shuffled_axis():
        bands = list(range(box))
        rng.shuffle(bands)
        order = []
        for b in bands:
            inner = list(range(box))
            rng.shuffle(inner)
            order += [b * box + i for i in inner]
        return order
    rows, cols = shuffled_axis(), shuffled_axis()
    labels = list(range(1, size + 1))
    rng.shuffle(labels)
    grid = [[labels[(box * (r % box) + r // box + c) % size] for c in cols] for r in rows]
    if rng.random() < 0.5:
        grid = [list(col) for col in zip(*grid)]
    return grid


def make_puzzle(box, rng, check_seconds):
    puzzle = full_grid(box, rng)
    size = box * box
    cells = [(r, c) for r in range(size) for c in range(size)]
    rng.shuffle(cells)
    for r, c in cells:
        keep = puzzle[r][c]
        puzzle[r][c] = 0
        if prop.count_solutions(puzzle, time_limit=check_seconds) != 1:
            puzzle[r][c] = keep          # not unique (or too slow to tell): put it back
    return puzzle


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, default=50, help="number of puzzles (default 50)")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--check-seconds", type=float, default=2.0,
                    help="time limit for one uniqueness check (default 2)")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "data", f"16x16_sample_{args.n}.txt")
    rng = random.Random(args.seed)
    start = time.perf_counter()
    lines = []
    for i in range(1, args.n + 1):
        p = make_puzzle(4, rng, args.check_seconds)
        clues = sum(v != 0 for row in p for v in row)
        lines.append(prop.to_text(p))
        print(f"  {i}/{args.n}: {clues} clues  ({time.perf_counter() - start:.0f} s so far)", flush=True)

    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        f.write(f"# {args.n} 16x16 puzzles, one solution each, made by make_16x16.py --seed {args.seed}\n")
        f.write("# One puzzle per line, row by row: '.' blank, 1-9 and A-G for digits 1-16\n")
        f.write("\n".join(lines) + "\n")
    print(f"Wrote {out}")
