Sudoku puzzle generator - final model (V4)

Requirements: Python 3.8 or newer. No third-party packages needed.
Keep PuzzleGeneratorV4.py, PropagationSolverFinal.py and backtrackerwithdiff.py in the same folder. The latter is the updated backtracking solver provided as backtrackerwithdiff(1).py, renamed for import. PropagationSolverInitial.py is included for independent score verification only.

Generate and verify a puzzle:
  python PuzzleGeneratorV4.py --band expert --method hc --seed 1000 --verify

Repeat the experiment (100 trials per method per band, seeds 1000-1099, 5-second soft limit):
  python PuzzleGeneratorV4.py --experiment 100 --seconds 5

Check the CSV against both propagation solvers and the updated backtracker:
  python verify_results.py

Play a puzzle:
  python PuzzleGeneratorV4.py --play medium

Difficulty: interim-compatible guesses (hidden singles disabled when scoring), with easy 0-16, medium 17-60, hard 61+, expert 150+. Expert overlaps hard intentionally. Uniqueness checks use the final solver with hidden singles enabled. A move is an attempted local-search change, including rejected changes, excluding initial clue removal. Caches are per solved grid. Generation time excludes the independent verification script. The 800 trials include 626 distinct puzzle boards; the same seeds are used for both methods. Timings depend on hardware. The supplied data are from the 5-second-budget experiment.

Files:
  generator_results.csv - original trial results
  verified_generator_results.csv - results with independent verification
  experiment.log - experiment summary
  verify_results.py - optional verification helper, not required for generation

Review the course generative AI policy and disclose assistance as required before submission.
