"""Final-model results for the propagation solver (Table 2 and Figure 3).

    python3 run_final.py              # every puzzle in data/ (about 5 minutes)
    python3 run_final.py --quick      # first 100 puzzles of each file (under a minute)
    python3 run_final.py --compare16  # also solve 16x16 WITHOUT hidden singles
                                      # (most hit the 30 s limit: about 20 more minutes)

For every 9x9 puzzle it runs the interim solver (PropagationSolverInitial.py,
the team's frozen difficulty meter, which also sets each puzzle's band) and
the final solver (PropagationSolverFinal.py) on the same machine, checks every
answer and that each puzzle has exactly one solution, and prints:
  - Table 2: search-free %, mean guesses and mean ms, interim vs final
  - Figure 3: % of 17-clue puzzles solved with no search
  - 16x16: final solver (and, with --compare16, the same solver without
    hidden singles), if a data/16x16_*.txt file exists (see make_16x16.py)
Per-puzzle rows go to results/results_final.csv.

Works on Windows, macOS and Linux (no signal.SIGALRM).
"""

import csv
import glob
import os
import statistics
import sys
import time

import PropagationSolverInitial as interim
import PropagationSolverFinal as final

EASY_MAX, MEDIUM_MAX = 16, 60     # same cutoffs as PuzzleGenerator (interim guesses)
LIMIT_16 = 30                     # seconds per 16x16 solve before giving up
HERE = os.path.dirname(os.path.abspath(__file__))


def band(g):
    return "Easy" if g <= EASY_MAX else ("Medium" if g <= MEDIUM_MAX else "Hard")


def load(path, quick):
    with open(path) as f:
        lines = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    return lines[:100] if quick else lines


def timed(solver, puzzle, **kw):
    board = [row[:] for row in puzzle]
    start = time.perf_counter()
    ok = solver.solve_sudoku(board, **kw)
    return board, ok, solver.guesses, (time.perf_counter() - start) * 1000


def run_9x9(name, path, quick):
    rows = []
    puzzles = load(path, quick)
    for i, text in enumerate(puzzles, 1):
        p = final.parse(text)
        b_i, ok_i, g_i, ms_i = timed(interim, p)
        b_f, ok_f, g_f, ms_f = timed(final, p)
        rows.append({
            "set": name, "puzzle": text, "band": band(g_i),
            "interim_guesses": g_i, "interim_ms": round(ms_i, 3),
            "final_guesses": g_f, "final_ms": round(ms_f, 3),
            "correct": ok_i and ok_f and b_i == b_f and final.is_valid_solution(b_f, p),
            "unique": final.count_solutions(p) == 1,
        })
        if i % 100 == 0 or i == len(puzzles):
            print(f"  {name}: {i}/{len(puzzles)}", flush=True)
    return rows


def summary(rs):
    gi = [r["interim_guesses"] for r in rs]
    gf = [r["final_guesses"] for r in rs]
    return (len(rs),
            100 * sum(g == 0 for g in gi) / len(rs), 100 * sum(g == 0 for g in gf) / len(rs),
            statistics.mean(gi), statistics.mean(gf),
            statistics.mean(r["interim_ms"] for r in rs), statistics.mean(r["final_ms"] for r in rs))


def print_table2(sample, clue17):
    print("\nTable 2: Interim vs. final solver (bands from interim guess counts)")
    head = ("Puzzle set", "Puzzles", "SF% int", "SF% fin", "Guess int", "Guess fin", "ms int", "ms fin")
    print("{:<12}{:>8}{:>9}{:>9}{:>11}{:>11}{:>9}{:>9}".format(*head))
    groups = [(b, [r for r in sample if r["band"] == b]) for b in ("Easy", "Medium", "Hard")]
    groups += [("All 1,000" if len(sample) == 1000 else "All sample", sample), ("17-clue", clue17)]
    for name, rs in groups:
        if rs:
            n, sfi, sff, gi, gf, mi, mf = summary(rs)
            print(f"{name:<12}{n:>8}{sfi:>9.1f}{sff:>9.1f}{gi:>11.1f}{gf:>11.1f}{mi:>9.2f}{mf:>9.2f}")
    print("SF% = solved with no search (0 guesses). Times are this machine only.")


def run_16x16(quick, compare):
    files = sorted(glob.glob(os.path.join(HERE, "data", "16x16_*.txt")))
    if not files:
        print("\n16x16: no data/16x16_*.txt file; run make_16x16.py to make one.")
        return []
    rows = []
    for path in files:
        puzzles = load(path, quick)
        name = os.path.basename(path)
        for i, text in enumerate(puzzles, 1):
            p = final.parse(text)
            row = {"set": name, "puzzle": text}
            for label, hs in (("final", True), ("no_hidden", False))[:2 if compare else 1]:
                b, ok, g, ms = timed(final, p, hidden_singles=hs, time_limit=LIMIT_16)
                row[f"{label}_solved"] = ok and final.is_valid_solution(b, p)
                row[f"{label}_timed_out"] = final.timed_out
                row[f"{label}_guesses"] = g
                row[f"{label}_ms"] = round(ms, 3)
            rows.append(row)
            if i % 10 == 0 or i == len(puzzles):
                print(f"  {name}: {i}/{len(puzzles)}", flush=True)

    print(f"\n16x16 puzzles ({len(rows)}), {LIMIT_16} s limit per solve")
    print("{:<26}{:>10}{:>15}{:>14}{:>12}{:>10}".format(
        "Solver", "Solved %", "Search-free %", "Mean guesses", "Mean ms", "Timeouts"))
    solvers = (("no_hidden", "Without hidden singles"), ("final", "Final (hidden singles)"))
    for label, title in (solvers if compare else solvers[1:]):
        done = [r for r in rows if r[f"{label}_solved"]]
        print(f"{title:<26}{100 * len(done) / len(rows):>10.1f}"
              f"{100 * sum(r[f'{label}_guesses'] == 0 for r in done) / len(rows):>15.1f}"
              f"{(statistics.mean(r[f'{label}_guesses'] for r in done) if done else 0):>14.1f}"
              f"{(statistics.mean(r[f'{label}_ms'] for r in done) if done else 0):>12.1f}"
              f"{sum(r[f'{label}_timed_out'] for r in rows):>10}")
    print("Means are over solved puzzles only.")
    return rows


def write_csv(path, rows):
    if not rows:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    quick = "--quick" in sys.argv
    sample = run_9x9("sample_1000", os.path.join(HERE, "data", "sample_1000.txt"), quick)
    clue17 = run_9x9("17clue_500", os.path.join(HERE, "data", "17clue_sample_500.txt"), quick)
    print_table2(sample, clue17)

    sf17 = 100 * sum(r["final_guesses"] == 0 for r in clue17) / len(clue17)
    print("\nFigure 3: 17-clue puzzles solved with no search (%)")
    print(f"  Simonis FC 0.0   Simonis HAC 70.0   Ours interim "
          f"{100 * sum(r['interim_guesses'] == 0 for r in clue17) / len(clue17):.1f}   Ours final {sf17:.1f}")

    every = sample + clue17
    print(f"\nAll {len(every)} 9x9 puzzles: correct solution {sum(r['correct'] for r in every)}, "
          f"exactly one solution {sum(r['unique'] for r in every)}")

    rows16 = run_16x16(quick, "--compare16" in sys.argv)
    write_csv(os.path.join(HERE, "results", "results_final.csv"), every)
    write_csv(os.path.join(HERE, "results", "results_16x16.csv"), rows16)
    print("\nPer-puzzle results written to results/")
