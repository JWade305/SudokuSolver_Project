
import random
import statistics
import time

EASY_MAX = 16
MEDIUM_MAX = 60

def validate_board(board):
    if not isinstance(board, list) or len(board) != 9:
        raise ValueError("Sudoku board must contain exactly 9 rows.")

    for row in board:
        if not isinstance(row, list) or len(row) != 9:
            raise ValueError("Each Sudoku row must contain exactly 9 values.")
        for value in row:
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError("Sudoku values must be integers from 0 to 9.")
            if value < 0 or value > 9:
                raise ValueError("Sudoku values must be integers from 0 to 9.")


def is_valid(board, num, pos):
    row, col = pos

    if num in board[row]:
        return False

    for r in range(9):
        if board[r][col] == num:
            return False

    box_row = (row // 3) * 3
    box_col = (col // 3) * 3

    for r in range(box_row, box_row + 3):
        for c in range(box_col, box_col + 3):
            if board[r][c] == num:
                return False

    return True


def get_candidates(board, row, col):
    return [
        num for num in range(1, 10)
        if is_valid(board, num, (row, col))
    ]


def find_empty_cell(board):
    best_cell = None
    best_candidates = None

    for row in range(9):
        for col in range(9):
            if board[row][col] == 0:
                candidates = get_candidates(board, row, col)

                if len(candidates) == 0:
                    return row, col, []

                if best_candidates is None or len(candidates) < len(best_candidates):
                    best_cell = (row, col)
                    best_candidates = candidates

                    if len(best_candidates) == 1:
                        return row, col, best_candidates

    if best_cell is None:
        return None

    return best_cell[0], best_cell[1], best_candidates


def solve_sudoku(board, stats=None, randomize=False, rng=None):

    validate_board(board)

    if stats is None:
        stats = {}

    counters = {
        "attempts": 0,
        "guesses": 0,
        "backtracks": 0,
        "search_nodes": 0,
        "forced_moves": 0,
    }

    if rng is None:
        rng = random.Random()

    def search():
        selected = find_empty_cell(board)

        if selected is None:
            return True

        row, col, candidates = selected

        if not candidates:
            return False

        is_guess = len(candidates) > 1

        if randomize and is_guess:
            rng.shuffle(candidates)

        if is_guess:
            counters["search_nodes"] += 1
        else:
            counters["forced_moves"] += 1

        for num in candidates:
            counters["attempts"] += 1

            if is_guess:
                counters["guesses"] += 1

            board[row][col] = num

            if search():
                return True

            board[row][col] = 0
            counters["backtracks"] += 1

        return False

    solved = search()
    stats.update(counters)
    return solved


def assess_difficulty(board, runs=100, seed=7):

    validate_board(board)

    if not isinstance(runs, int) or runs < 1:
        raise ValueError("runs must be a positive integer.")

    guess_counts = []
    attempt_counts = []
    backtrack_counts = []
    search_node_counts = []
    solve_times = []
    solved_runs = 0

    master_rng = random.Random(seed)

    for _ in range(runs):
        test_board = [row[:] for row in board]
        run_rng = random.Random(master_rng.randrange(0, 2**32))
        run_stats = {}

        start = time.perf_counter()
        solved = solve_sudoku(
            test_board,
            stats=run_stats,
            randomize=True,
            rng=run_rng,
        )
        solve_times.append((time.perf_counter() - start) * 1000)

        if solved:
            solved_runs += 1
            guess_counts.append(run_stats["guesses"])
            attempt_counts.append(run_stats["attempts"])
            backtrack_counts.append(run_stats["backtracks"])
            search_node_counts.append(run_stats["search_nodes"])

    if solved_runs == 0:
        return "Unsolvable", {
            "runs": runs,
            "solved_runs": 0,
            "mean_guesses": None,
            "min_guesses": None,
            "median_guesses": None,
            "max_guesses": None,
            "mean_attempts": None,
            "mean_backtracks": None,
            "mean_search_nodes": None,
            "mean_time_ms": statistics.mean(solve_times),
        }

    mean_guesses = statistics.mean(guess_counts)

    if mean_guesses <= EASY_MAX:
        difficulty = "Easy"
    elif mean_guesses <= MEDIUM_MAX:
        difficulty = "Medium"
    else:
        difficulty = "Hard"

    rating_stats = {
        "runs": runs,
        "solved_runs": solved_runs,
        "mean_guesses": mean_guesses,
        "min_guesses": min(guess_counts),
        "median_guesses": statistics.median(guess_counts),
        "max_guesses": max(guess_counts),
        "mean_attempts": statistics.mean(attempt_counts),
        "mean_backtracks": statistics.mean(backtrack_counts),
        "mean_search_nodes": statistics.mean(search_node_counts),
        "mean_time_ms": statistics.mean(solve_times),
    }

    return difficulty, rating_stats


if __name__ == "__main__":

    puzzle = [
        [0, 0, 3, 0, 2, 0, 6, 0, 0],
        [9, 0, 0, 3, 0, 5, 0, 0, 1],
        [0, 0, 1, 8, 0, 6, 4, 0, 0],
        [0, 0, 8, 1, 0, 2, 9, 0, 0],
        [7, 0, 0, 0, 0, 0, 0, 0, 8],
        [0, 0, 6, 7, 0, 8, 2, 0, 0],
        [0, 0, 2, 6, 0, 9, 5, 0, 0],
        [8, 0, 0, 2, 0, 3, 0, 0, 9],
        [0, 0, 5, 0, 1, 0, 3, 0, 0],
    ]

    difficulty, rating = assess_difficulty(puzzle, runs=100)
    print("Difficulty:", difficulty)
    print("Mean guesses:", round(rating["mean_guesses"], 2))
    print("Min / median / max guesses:",
          rating["min_guesses"],
          rating["median_guesses"],
          rating["max_guesses"])
    print("Mean solve time (ms):", round(rating["mean_time_ms"], 3))

    solved_board = [row[:] for row in puzzle]
    solve_stats = {}
    if solve_sudoku(solved_board, stats=solve_stats):
        print("\nSolved Sudoku:")
        for row in solved_board:
            print(row)
        print("\nSingle-run statistics:", solve_stats)
    else:
        print("No solution exists.")
