Sudoku puzzle generator - final model

Requirements: Python 3.8 or newer. No third-party packages needed.
Keep PuzzleGeneratorFinal.py, PropagationSolverFinal.py and backtrackerwithdiff.py in the same folder.

Generate and verify a puzzle:
  python PuzzleGeneratorFinal.py --band expert --method hc --seed 1000 --verify

Repeat the experiment (100 trials per method per band, seeds 1000-1099, 5-second soft limit):
  python PuzzleGeneratorFinal.py --experiment 100 --seconds 5

Check the CSV against both propagation solvers and the updated backtracker.

Play a puzzle:
  python PuzzleGeneratorFinal.py --play medium

Difficulty: interim-compatible guesses (hidden singles disabled when scoring), with easy 0-16, medium 17-60, hard 61+, expert 150+. Expert overlaps hard intentionally. Uniqueness checks use the final solver with hidden singles enabled. A move is an attempted local-search change, including rejected changes, excluding initial clue removal. Caches are per solved grid. Generation time excludes the independent verification script. The 800 trials include 626 distinct puzzle boards; the same seeds are used for both methods. Timings depend on hardware. The supplied data are from the 5-second-budget experiment.

