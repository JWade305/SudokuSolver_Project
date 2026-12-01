
import PuzzleGeneratorFinal as generator
import backtrackerwithdiff as solver

requested_difficulty = "hard"
generation_method = "sa"

max_attempts = 10
generation_time = 5


print("Requested difficulty:", requested_difficulty)

matching_result = None
matching_stats = None

for attempt in range(1, max_attempts + 1):

    print(f"\nGenerating puzzle: Attempt {attempt}/{max_attempts}")

    result = generator.generate(
        requested_difficulty,
        generation_method,
        max_seconds=generation_time
    )

    actual_difficulty, stats = solver.assess_difficulty(
        result["puzzle"],
        runs=100
    )

    print("Generator difficulty:", result["band"])
    print("Backtracking difficulty:", actual_difficulty)
    print("Mean guesses:", round(stats["mean_guesses"], 2))

    if actual_difficulty.lower() == requested_difficulty.lower():

        matching_result = result
        matching_stats = stats

        print("\nFound a matching puzzle!")
        break


if matching_result is None:

    print("\nCould not find a matching puzzle.")
    print("Try increasing max_attempts or generation_time.")

else:

    print("\nFINAL RESULTS")
    print("--------------------------")
    print("Requested difficulty:", requested_difficulty)
    print("Measured difficulty:", actual_difficulty)
    print("Mean guesses:", round(matching_stats["mean_guesses"], 2))
    print("Mean backtracks:", round(matching_stats["mean_backtracks"], 2))
    print("Mean solve time (ms):", round(matching_stats["mean_time_ms"], 2))

    print("\nGenerated Sudoku Puzzle:")

    for row in matching_result["puzzle"]:
        print(row)
