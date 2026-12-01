# Sudoku puzzle generator - final model (V4)
# Hill climbing and simulated annealing change which cells are clues.
# Difficulty is measured using guesses from the propagation solver.
#
# Improvements from the interim presentation (slides 9 and 10):
# 1. Count moves for both search methods.
# 2. Test a harder difficulty band (expert).
# 3. Cache scores to avoid solving the same puzzle again.
# 4. Repeat the experiment and save the results for tables and graphs.
#
# Run: python PuzzleGeneratorV4.py --band expert --method hc --verify
# Test: python PuzzleGeneratorV4.py --experiment 100

import argparse
import csv
import math
import random
import statistics
import time

import PropagationSolverFinal as prop
import backtrackerwithdiff as base

# Difficulty bands
# Difficulty = number of guesses the propagation solver makes.
EASY_MAX = 16      # easy: 0 to 16 guesses
MEDIUM_MAX = 60    # medium: 17 to 60, hard: 61+
BANDS = {
    "easy": (0, EASY_MAX),
    "medium": (EASY_MAX + 1, MEDIUM_MAX),
    "hard": (MEDIUM_MAX + 1, math.inf),
    # New harder test: 150+ guesses. Hard still includes 61+ for comparison.
    "expert": (150, math.inf),
}

# How many clues the first puzzle is cut down to (starting point).
# The search can add or remove clues after that. 0 means "remove as many as possible".
START_CLUES = {"easy": 38, "medium": 30, "hard": 0, "expert": 0}

ALL_CELLS = [(r, c) for r in range(9) for c in range(9)]



def random_solution(rng):
    board = [[0] * 9 for _ in range(9)]
    for k in range(3):
        digits = list(range(1, 10))
        rng.shuffle(digits)
        for i, d in enumerate(digits):
            board[3 * k + i // 3][3 * k + i % 3] = d
    if not prop.solve_sudoku(board, hidden_singles=False):
        raise RuntimeError("Could not create a solved grid")
    return board


def to_board(solution, clues):
    board = [[0] * 9 for _ in range(9)]
    for r, c in clues:
        board[r][c] = solution[r][c]
    return board


def is_unique(solution, clues):
    # The propagation solver stops counting once it finds 2 solutions.
    return prop.count_solutions(to_board(solution, clues), limit=2) == 1


def rate(solution, clues):
    # Count how many guesses the solver needs to finish the puzzle.
    board = to_board(solution, clues)
    # Keep interim guess counts so old and new bands are comparable.
    if not prop.solve_sudoku(board, hidden_singles=False):
        raise RuntimeError("Could not score puzzle")
    return prop.guesses


def band_of(score):
    # Expert also counts as hard, but show the more specific label.
    for name in ("expert", "easy", "medium", "hard"):
        lo, hi = BANDS[name]
        if lo <= score <= hi:
            return name
    return "hard"


def cost(score, band):
    # Cost is 0 when the puzzle is in the requested band.
    lo, hi = BANDS[band]
    if score < lo:
        return lo - score
    if score > hi:
        return score - hi
    return 0


def initial_puzzle(band, rng):
    # Start with a solved grid and remove clues while keeping one solution.
    solution = random_solution(rng)
    clues = set(ALL_CELLS)
    order = ALL_CELLS[:]
    rng.shuffle(order)
    for cell in order:
        if len(clues) <= START_CLUES[band]:
            break
        trial = clues - {cell}
        if is_unique(solution, trial):
            clues = trial
    return solution, clues


def neighbour(solution, clues, rng, cache=None):
    # Try removing, adding or swapping a clue. Return None if not unique.
    blanks = [c for c in ALL_CELLS if c not in clues]
    roll = rng.random()
    new = set(clues)
    if roll < 0.2 and len(clues) > 17:                 # remove a clue
        new.remove(rng.choice(list(clues)))
    elif roll < 0.4 and blanks:                        # add a clue
        new.add(rng.choice(blanks))
        # Adding a correct clue cannot introduce another solution.
        if cache is not None:
            cache.unique[frozenset(new)] = True
        return new
    elif blanks:                                       # swap a clue with a blank cell
        new.remove(rng.choice(list(clues)))
        new.add(rng.choice(blanks))
    if cache is None:
        valid = is_unique(solution, new)
    else:
        valid = cache.is_unique(new)
    if valid:
        return new
    return None

# New: remember scores and uniqueness checks for one solved grid.
# Start a fresh cache whenever a new solved grid is made.
class EvaluationCache:
    def __init__(self, solution, stats):
        self.solution = solution
        self.stats = stats
        self.scores = {}
        self.unique = {}

    def rate(self, clues):
        key = frozenset(clues)
        if key in self.scores:
            self.stats["score_cache_hits"] += 1
        else:
            self.stats["score_calls"] += 1
            self.scores[key] = rate(self.solution, clues)
        return self.scores[key]

    def is_unique(self, clues):
        key = frozenset(clues)
        if key in self.unique:
            self.stats["unique_cache_hits"] += 1
        else:
            self.stats["unique_calls"] += 1
            self.unique[key] = is_unique(self.solution, clues)
        return self.unique[key]


# New: one attempted change counts as one move, even if it is rejected.
# Removing clues to make the starting puzzle does not count as a move.
def new_stats():
    return {
        "moves": 0,
        "valid_moves": 0,
        "accepted_moves": 0,
        "invalid_moves": 0,
        "score_calls": 0,
        "score_cache_hits": 0,
        "unique_calls": 0,
        "unique_cache_hits": 0,
        "starts": 0,
        "initial_hits": 0,
    }


# Start a puzzle and set up its cache.
def start_search(band, rng, stats):
    solution, clues = initial_puzzle(band, rng)
    stats["starts"] += 1
    cache = EvaluationCache(solution, stats)
    cache.unique[frozenset(clues)] = True
    score = cache.rate(clues)
    return solution, clues, score, cache


# Hill climbing: accept changes that improve or keep the same cost.
# Restart if too many moves fail to improve the puzzle.
def hill_climb(band, rng, max_seconds=20, patience=300):
    start = time.perf_counter()
    best = None
    stats = new_stats()

    while best is None or time.perf_counter() - start < max_seconds:
        solution, clues, score, cache = start_search(band, rng, stats)
        current = cost(score, band)
        if best is None or current < best[3]:
            best = (solution, set(clues), score, current)
        if current == 0:
            stats["initial_hits"] += 1
            break

        stuck = 0
        while current > 0 and stuck < patience:
            if time.perf_counter() - start >= max_seconds:
                break

            stats["moves"] += 1  # New: count every attempted HC move.
            cand = neighbour(solution, clues, rng, cache)
            if cand is None:
                stats["invalid_moves"] += 1
                stuck += 1
                continue

            stats["valid_moves"] += 1
            cand_score = cache.rate(cand)
            cand_cost = cost(cand_score, band)
            if cand_cost < current:
                stuck = 0
            else:
                stuck += 1

            if cand_cost <= current:
                stats["accepted_moves"] += 1
                clues, score, current = cand, cand_score, cand_cost
                if current < best[3]:
                    best = (solution, set(clues), score, current)

        if best[3] == 0:
            break

    return best, stats


# Simulated annealing: sometimes accept a worse move to avoid getting stuck.
# Lower the temperature as the search goes on, then heat it up again.
def simulated_annealing(band, rng, max_seconds=20, t_start=3.0,
                        t_end=0.05, cooling=0.995):
    start = time.perf_counter()
    stats = new_stats()
    solution, clues, score, cache = start_search(band, rng, stats)
    current = cost(score, band)
    best = (solution, set(clues), score, current)
    temp = t_start

    if current == 0:
        stats["initial_hits"] += 1

    while current > 0 and time.perf_counter() - start < max_seconds:
        stats["moves"] += 1  # New: count every attempted SA move.
        cand = neighbour(solution, clues, rng, cache)
        if cand is None:
            stats["invalid_moves"] += 1
        else:
            stats["valid_moves"] += 1
            cand_score = cache.rate(cand)
            cand_cost = cost(cand_score, band)
            delta = cand_cost - current

            # Always accept a better or equal move. A worse move has a chance.
            if delta <= 0 or rng.random() < math.exp(-delta / temp):
                stats["accepted_moves"] += 1
                clues, score, current = cand, cand_score, cand_cost
                if current < best[3]:
                    best = (solution, set(clues), score, current)

        temp *= cooling
        if temp < t_end:
            temp = t_start

    return best, stats


# Generate one puzzle and return its results.
def generate(band="medium", method="sa", seed=None, max_seconds=20):
    if band not in BANDS or method not in ("hc", "sa"):
        raise ValueError("Unknown difficulty or method")
    if not math.isfinite(max_seconds) or max_seconds <= 0:
        raise ValueError("Time limit must be positive and finite")
    rng = random.Random(seed)
    t0 = time.perf_counter()
    if method == "hc":
        best, stats = hill_climb(band, rng, max_seconds)
    else:
        best, stats = simulated_annealing(band, rng, max_seconds)
    solution, clues, score, final_cost = best
    puzzle = to_board(solution, clues)
    result = {
        "puzzle": puzzle,
        "solution": solution,
        "clues": len(clues),
        "guesses": score,
        "band": band_of(score),
        "requested": band,
        "in_band": final_cost == 0,
        "unique": prop.count_solutions(puzzle) == 1,
        "seconds": time.perf_counter() - t0,
    }
    result.update(stats)
    return result


def verify_with_baseline(result):
    # Double-check a puzzle with the updated backtracking solver.
    board = [row[:] for row in result["puzzle"]]
    return base.solve_sudoku(board) and board == result["solution"]


def print_board(board):
    for r in range(9):
        if r and r % 3 == 0:
            print("------+-------+------")
        parts = []
        for c in range(9):
            parts.append(str(board[r][c]) if board[r][c] else ".")
            if c in (2, 5):
                parts.append("|")
        print(" ".join(parts))


# New: include move counts in the experiment and save every trial to CSV.
# 100 trials per method per band = 600 original trials + 200 expert trials.
def experiment(n, seconds=20, bands=None, output="generator_results.csv"):
    if n <= 0:
        raise ValueError("Number of trials must be positive")
    if bands is None:
        bands = BANDS
    rows = []
    print("Band      Method    Hit %    Mean s    Moves (all)    Moves (hits)    Accepted")

    for band in bands:
        for method in ("hc", "sa"):
            group = []
            for i in range(n):
                # Use the same seeds for both methods for a fair comparison.
                seed = 1000 + i
                res = generate(band, method, seed, seconds)
                row = {"seed": seed, "method": method}
                for key in res:
                    if key not in ("puzzle", "solution"):
                        row[key] = res[key]
                row["puzzle"] = "".join(str(v) for r in res["puzzle"] for v in r)
                group.append(row)
                rows.append(row)

            hits = [r for r in group if r["in_band"] and r["unique"]]
            hit_percent = 100 * len(hits) / n
            mean_time = statistics.mean(r["seconds"] for r in group)
            mean_moves = statistics.mean(r["moves"] for r in group)
            mean_accepted = statistics.mean(r["accepted_moves"] for r in group)
            hit_moves = "N/A"
            if hits:
                hit_moves = f"{statistics.mean(r['moves'] for r in hits):.2f}"
            print(f"{band:<9} {method:<7} {hit_percent:7.1f} {mean_time:9.3f} "
                  f"{mean_moves:12.2f} {hit_moves:>13} {mean_accepted:10.2f}", flush=True)

            # Save after each group so finished results are not lost.
            with open(output, "w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)

    print(f"Trial data saved to {output}")


def calibrate(n):
    # Sample puzzles to help choose the difficulty cutoffs.
    if n <= 0:
        raise ValueError("Number of puzzles must be positive")
    rng = random.Random(7)
    scores = []
    for _ in range(n):
        solution = random_solution(rng)
        clues = set(ALL_CELLS)
        order = ALL_CELLS[:]
        rng.shuffle(order)
        for cell in order[:rng.randint(40, 60)]:
            if is_unique(solution, clues - {cell}):
                clues.remove(cell)
        scores.append(rate(solution, clues))
    scores.sort()
    print(f"{n} puzzles; 33rd percentile = {scores[n // 3]}, 66th = {scores[2 * n // 3]}, max = {scores[-1]}")


# Playable game
def play(band):
    # Play the generated puzzle in the terminal.
    print(f"Generating a {band} puzzle...")
    res = generate(band, "sa")
    board = res["puzzle"]
    given = [[v != 0 for v in row] for row in board]
    if not res["in_band"]:
        print(f"Target not reached; playing a {res['band']} puzzle instead.")
    print("Enter 'row col digit' (1-9), 'row col 0' to clear, 'hint', 'solve' or 'quit'.")
    while True:
        print_board(board)
        if board == res["solution"]:
            print("Solved! Nice work.")
            return
        cmd = input("> ").split()
        if cmd == ["quit"]:
            return
        if cmd == ["solve"]:
            print_board(res["solution"])
            return
        if cmd == ["hint"]:
            r, c = next((r, c) for r, c in ALL_CELLS if board[r][c] != res["solution"][r][c])
            board[r][c] = res["solution"][r][c]
            print(f"Row {r + 1}, col {c + 1} = {board[r][c]}")
            continue
        try:
            r, c, d = (int(x) for x in cmd)
            if not (1 <= r <= 9 and 1 <= c <= 9 and 0 <= d <= 9):
                raise ValueError
        except ValueError:
            print("Try e.g. '3 4 7'.")
            continue
        if given[r - 1][c - 1]:
            print("That cell is a clue.")
        else:
            board[r - 1][c - 1] = d
            if d and d != res["solution"][r - 1][c - 1]:
                print("(That digit does not match the solution.)")


# Command-line: reads what player types after "python PuzzleGeneratorV4.py"
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Sudoku puzzle generator (HC / SA)")
    ap.add_argument("--band", choices=list(BANDS))
    ap.add_argument("--method", choices=["hc", "sa"])
    ap.add_argument("--seed", type=int)
    ap.add_argument("--seconds", type=float, default=20, help="time limit per puzzle")
    ap.add_argument("--play", choices=list(BANDS), help="play a generated puzzle")
    ap.add_argument("--experiment", type=int, metavar="N", help="N puzzles per band per method")
    ap.add_argument("--calibrate", type=int, metavar="N")
    ap.add_argument("--output", default="generator_results.csv", help="experiment CSV path")
    ap.add_argument("--verify", action="store_true", help="also check with the baseline solver")
    args = ap.parse_args()

    if args.play:
        play(args.play)
    elif args.experiment is not None:
        experiment(args.experiment, args.seconds, [args.band] if args.band else None, args.output)
    elif args.calibrate is not None:
        calibrate(args.calibrate)
    else:
        for band in ([args.band] if args.band else BANDS):
            for method in ([args.method] if args.method else ["hc", "sa"]):
                res = generate(band, method, args.seed, args.seconds)
                print(f"\n=== requested {band} via {'hill climbing' if method == 'hc' else 'simulated annealing'} ===")
                print_board(res["puzzle"])
                line = (f"clues {res['clues']}  guesses {res['guesses']}  band {res['band']}  "
                        f"unique {'yes' if res['unique'] else 'no'}  in band {'yes' if res['in_band'] else 'no'}  "
                        f"time {res['seconds']:.2f}s  moves {res['moves']}  accepted {res['accepted_moves']}  "
                        f"score cache hits {res['score_cache_hits']}  uniqueness cache hits {res['unique_cache_hits']}")
                if args.verify:
                    line += f"  baseline agrees {'yes' if verify_with_baseline(res) else 'no'}"
                print(line)
