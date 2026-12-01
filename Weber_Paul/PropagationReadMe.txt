Propagation Solver, final model (Paul Weber), Sudoku Solvers 2, CS 3368 Fall 2026

SETUP
- Python 3.8 or newer. Check with: python3 --version  (on Windows: python --version)
- Nothing to install (standard library only).
- Run all commands from this folder. No file paths are hard-coded.
- Works on Windows, macOS and Linux.

FILES
- PropagationSolverFinal.py    The final model. Backtracking with MRV, plus
                               constraint propagation: naked singles (forward
                               checking + AC-3, as in the interim model) and,
                               new, hidden singles. Any grid size (9x9, 16x16,
                               25x25). solve_sudoku(board) fills a board in
                               place (0 = blank) and sets `guesses`;
                               count_solutions(board) checks uniqueness (stops
                               at 2). hidden_singles=False turns the new step
                               off; time_limit=seconds stops a long solve.
- PropagationSolverInitial.py  The interim model, unchanged. Kept because it is
                               the team's difficulty meter: PuzzleGenerator.py
                               and the difficulty bands use its guess counts.
- run_final.py                 Runs both solvers on every puzzle in data/,
                               checks each answer, prints Table 2, Figure 3 and
                               the 16x16 results, writes results/*.csv.
- make_16x16.py                Makes the 16x16 test set (seeded, so it is
                               reproducible).
- data/sample_1000.txt         1,000 random 9x9 puzzles with one solution each.
- data/17clue_sample_500.txt   500 of the 49,157 known 17-clue puzzles
                               (Gordon Royle's collection, via
                               github.com/acs40/sudoku-17-clues).
- data/16x16_sample_50.txt     50 16x16 puzzles with one solution each, made by
                               make_16x16.py --seed 2026. Digits 10-16 are A-G.

RUN
1. Demo (two puzzles, under a second):
       python3 PropagationSolverFinal.py
   Both puzzles print "Guesses: 0 ... Unique: yes". The second is a 17-clue
   puzzle that the interim solver needs 30 guesses for.

2. Final results (all 1,500 9x9 puzzles + 50 16x16 puzzles, about 5 minutes):
       python3 run_final.py
   Quick check on 100 puzzles per file (under a minute):
       python3 run_final.py --quick
   Optional, the 16x16 comparison on slide 5 (also solves 16x16 without
   hidden singles; 35 of 50 hit the 30 s limit, so about 20 more minutes):
       python3 run_final.py --compare16
   Ends with: All 1500 9x9 puzzles: correct solution 1500, exactly one solution 1500
   Guess counts are exact; times vary by machine.

3. Optional, rebuild the 16x16 data (about 12 minutes):
       python3 make_16x16.py

Difficulty bands (shared by the team, from interim guesses): easy 0-16,
medium 17-60, hard 61+.

CHECK THAT THE NEW STEP IS THE ONLY CHANGE
With hidden_singles=False the final solver makes exactly the same guesses as
PropagationSolverInitial.py on every puzzle (same cell choice, same digit
order); it is only faster, because domains are bitmasks instead of sets.
