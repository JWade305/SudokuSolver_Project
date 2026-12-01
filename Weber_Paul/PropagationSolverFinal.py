"""Propagation solver, final model (Paul Weber, Sudoku Solvers 2).

Changes from PropagationSolverInitial.py:
  1. Hidden singles. If a digit has only one possible cell left in a row,
     column or box, it goes there. The interim solver only used naked singles
     (a cell with one digit left), i.e. forward checking + AC-3.
  2. Any grid size. The box size is read from the board, so 9x9 (box 3),
     16x16 (box 4) and 25x25 (box 5) all work. Digits run 1..N.
  3. Optional time limit that works on every OS (the interim run script used
     signal.SIGALRM, which does not exist on Windows).
  4. Each cell's possible digits are stored as a bitmask (bit d-1 set means
     digit d is still possible). Copying a board for a guess is one list copy
     instead of N*N set copies.

Same interface as the interim solver, so other code can switch by changing
one import:
  solve_sudoku(board)    fills `board` in place, returns True if solved,
                         and sets the module variable `guesses`.
  count_solutions(board) 0, 1 or 2 (stops at `limit`); 1 means unique.

Both take hidden_singles=False to turn change 1 off. With it off, guess counts
match PropagationSolverInitial.py exactly (same MRV tie-break, same digit
order), which run_final.py checks.
"""

import math
import time

guesses = 0        # difficulty score of the last puzzle solved
timed_out = False  # True if the last solve_sudoku call hit its time limit


class _Timeout(Exception):
    pass


try:                                  # Python 3.10+
    _popcount = int.bit_count
except AttributeError:                # Python 3.8 / 3.9
    def _popcount(mask):
        return bin(mask).count("1")


class Geometry:
    """Cells, units and peers for an N x N grid with n x n boxes (N = n*n).
    Cells are numbered 0..N*N-1 row by row."""

    def __init__(self, box):
        self.box = box
        self.size = size = box * box
        self.cells = size * size
        self.all_digits = (1 << size) - 1

        rows = [[r * size + c for c in range(size)] for r in range(size)]
        cols = [[r * size + c for r in range(size)] for c in range(size)]
        boxes = [[(br + r) * size + (bc + c) for r in range(box) for c in range(box)]
                 for br in range(0, size, box) for bc in range(0, size, box)]
        self.units = rows + cols + boxes

        peers = [set() for _ in range(self.cells)]
        for unit in self.units:
            for cell in unit:
                peers[cell].update(unit)
        for cell in range(self.cells):
            peers[cell].discard(cell)
        self.peers = [tuple(sorted(p)) for p in peers]


_GEOMETRY = {}


def geometry_for(size):
    """Geometry for an N x N board (cached). N must be a perfect square."""
    if size not in _GEOMETRY:
        box = math.isqrt(size)
        if box * box != size or size < 4:
            raise ValueError(f"board is {size}x{size}; size must be 4, 9, 16, 25, ...")
        _GEOMETRY[size] = Geometry(box)
    return _GEOMETRY[size]


def _is_single(mask):
    return mask & (mask - 1) == 0


def propagate(g, d, queue, hidden_singles=True):
    """Run constraint propagation on domains `d` (a list of bitmasks) until
    nothing changes. `queue` holds cells that were just reduced to one digit.
    Returns False if a contradiction is found (a cell or a digit has no place)."""
    peers, units, all_digits = g.peers, g.units, g.all_digits
    while True:
        # Naked singles (forward checking + AC-3, as in the interim model):
        # a placed digit is removed from all 20 (9x9) peers.
        while queue:
            cell = queue.pop()
            bit = d[cell]
            for p in peers[cell]:
                if d[p] & bit:
                    d[p] &= ~bit
                    if d[p] == 0:
                        return False
                    if _is_single(d[p]):
                        queue.append(p)
        if not hidden_singles:
            return True

        # Hidden singles: in each unit, find digits that fit exactly one cell.
        changed = False
        for unit in units:
            once = more = 0
            for cell in unit:
                m = d[cell]
                more |= once & m    # digits seen in 2+ cells
                once |= m           # digits seen in 1+ cells
            if once != all_digits:
                return False        # some digit has no cell left in this unit
            only = once & ~more     # digits with exactly one cell
            if not only:
                continue
            for cell in unit:
                m = d[cell] & only
                if m and d[cell] != m:
                    if not _is_single(m):
                        return False  # two digits forced into one cell
                    d[cell] = m
                    queue.append(cell)
                    changed = True
        if not changed:
            return True


def make_domains(board, hidden_singles=True):
    """Bitmask domains after placing and propagating the clues.
    Returns (geometry, domains), or (geometry, None) if the clues contradict."""
    g = geometry_for(len(board))
    d = [g.all_digits] * g.cells
    queue = []
    for r, row in enumerate(board):
        if len(row) != g.size:
            raise ValueError("board is not square")
        for c, v in enumerate(row):
            if v:
                if not 1 <= v <= g.size:
                    raise ValueError(f"digit {v} out of range 1..{g.size}")
                d[r * g.size + c] = 1 << (v - 1)
                queue.append(r * g.size + c)
    if not propagate(g, d, queue, hidden_singles):
        return g, None
    return g, d


def pick_cell(d):
    """MRV: the open cell with the fewest digits left (first one in row-major
    order on ties, like the interim solver). None if every cell is filled."""
    best, best_count = None, 1 << 30
    for cell, m in enumerate(d):
        if m & (m - 1):                 # more than one digit left
            k = _popcount(m)
            if k < best_count:
                best, best_count = cell, k
                if k == 2:
                    break
    return best


def _digits(mask):
    """Single-digit bitmasks in `mask`, smallest digit first."""
    while mask:
        low = mask & -mask
        yield low
        mask ^= low


def _search(g, d, hidden_singles, deadline):
    global guesses
    if deadline is not None and time.perf_counter() > deadline:
        raise _Timeout
    cell = pick_cell(d)
    if cell is None:
        return d
    for bit in _digits(d[cell]):
        guesses += 1
        trial = d[:]                    # a copy, so undo is free
        trial[cell] = bit
        if propagate(g, trial, [cell], hidden_singles):
            result = _search(g, trial, hidden_singles, deadline)
            if result is not None:
                return result
    return None


def solve_sudoku(board, hidden_singles=True, time_limit=None):
    """Fill `board` (N x N list of lists, 0 = blank) in place.
    Returns True if solved. Sets `guesses`; sets `timed_out` and returns False
    if `time_limit` seconds pass first."""
    global guesses, timed_out
    guesses, timed_out = 0, False
    g, d = make_domains(board, hidden_singles)
    if d is None:
        return False
    deadline = None if time_limit is None else time.perf_counter() + time_limit
    try:
        result = _search(g, d, hidden_singles, deadline)
    except _Timeout:
        timed_out = True
        return False
    if result is None:
        return False
    for cell, m in enumerate(result):
        board[cell // g.size][cell % g.size] = m.bit_length()
    return True


def count_solutions(board, limit=2, hidden_singles=True, time_limit=None):
    """Number of solutions, stopping at `limit` (so 0, 1 or 2 by default).
    Exactly 1 means the puzzle is unique. Does not change `board`.
    Returns None if `time_limit` seconds pass first."""
    g, d = make_domains(board, hidden_singles)
    if d is None:
        return 0
    deadline = None if time_limit is None else time.perf_counter() + time_limit
    try:
        return _count(g, d, limit, hidden_singles, deadline)
    except _Timeout:
        return None


def _count(g, d, limit, hidden_singles, deadline):
    if deadline is not None and time.perf_counter() > deadline:
        raise _Timeout
    cell = pick_cell(d)
    if cell is None:
        return 1
    total = 0
    for bit in _digits(d[cell]):
        trial = d[:]
        trial[cell] = bit
        if propagate(g, trial, [cell], hidden_singles):
            total += _count(g, trial, limit - total, hidden_singles, deadline)
            if total >= limit:
                break
    return total


# ---------- text format helpers (used by run_final.py and make_16x16.py) ----------
# One puzzle per line, row by row. '.' or '0' is a blank; 1-9 are digits 1-9;
# A-P are digits 10-25 (so 16x16 uses 1-9 and A-G).
_SYMBOLS = "123456789ABCDEFGHIJKLMNOP"


def parse(text):
    text = text.strip()
    size = math.isqrt(len(text))
    if size * size != len(text):
        raise ValueError(f"puzzle has {len(text)} characters, not a square number")
    values = [0 if ch in ".0" else _SYMBOLS.index(ch.upper()) + 1 for ch in text]
    return [values[r * size:(r + 1) * size] for r in range(size)]


def to_text(board):
    return "".join("." if v == 0 else _SYMBOLS[v - 1] for row in board for v in row)


def is_valid_solution(board, puzzle):
    """Every row, column and box holds 1..N once, and every clue is unchanged."""
    g = geometry_for(len(board))
    flat = [v for row in board for v in row]
    full = set(range(1, g.size + 1))
    units_ok = all({flat[c] for c in unit} == full for unit in g.units)
    clues_ok = all(p in (0, b) for prow, brow in zip(puzzle, board) for p, b in zip(prow, brow))
    return units_ok and clues_ok


if __name__ == "__main__":
    puzzle = [
        [5, 3, 0, 0, 7, 0, 0, 0, 0],
        [6, 0, 0, 1, 9, 5, 0, 0, 0],
        [0, 9, 8, 0, 0, 0, 0, 6, 0],
        [8, 0, 0, 0, 6, 0, 0, 0, 3],
        [4, 0, 0, 8, 0, 3, 0, 0, 1],
        [7, 0, 0, 0, 2, 0, 0, 0, 6],
        [0, 6, 0, 0, 0, 0, 2, 8, 0],
        [0, 0, 0, 4, 1, 9, 0, 0, 5],
        [0, 0, 0, 0, 8, 0, 0, 7, 9]
    ]
    # A 17-clue puzzle: the interim solver needs guesses, hidden singles do not.
    hard = parse(".234...........1........56.....1........65.....9.....86......4.8....3......8....7")  # first puzzle in data/17clue_sample_500.txt

    for name, p in (("Example", puzzle), ("17-clue", hard)):
        unique = count_solutions(p) == 1
        board = [row[:] for row in p]
        start = time.perf_counter()
        solved = solve_sudoku(board)
        ms = (time.perf_counter() - start) * 1000
        print(f"{name} puzzle:")
        if solved:
            for row in board:
                print(row)
            print(f"Guesses: {guesses}   Time: {ms:.2f} ms   Unique: {'yes' if unique else 'no'}\n")
        else:
            print("No solution exists.\n")
