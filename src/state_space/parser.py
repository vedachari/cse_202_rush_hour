"""
Read and write Rush Hour boards in the README's text format.

A board is n lines of n characters (n = 6 for this project):
    A          target car (horizontal, length 2)
    B, C, ...  other vehicles; each letter covers its vehicle's cells
    . or o     empty cell ('o' is what the michaelfogleman.com database uses)
    x          wall

The single-line form (all n*n characters on one line, as in the online
database) is also accepted.
"""

import math
from pathlib import Path
from typing import NamedTuple, Optional

from src.state_space.graph_implementation import EMPTY, Graph
from src.state_space.vehicle import HORIZONTAL, VERTICAL, Car, Truck, Vehicle

EMPTY_CHARS = {".", "o"}
WALL_CHAR = "x"

# rush1000.txt sits at the repo root (two folders up from this file).
DATABASE_PATH = Path(__file__).resolve().parents[2] / "rush1000.txt"


class Puzzle(NamedTuple):
    """One line of the database: '<moves> <board> <cluster size>'."""
    optimal_moves: int | float  # length of the optimal solution, or math.inf if unsolvable
    board: str          # the 36-character board string
    cluster_size: int   # number of boards reachable from this one
    graph: Graph        # the parsed board, ready to search


def load_database(path: str | Path = DATABASE_PATH, limit: Optional[int] = None) -> list[Puzzle]:
    """
    Load puzzles from Fogleman's database file (rush1000.txt by default).
    `limit` loads only the first `limit` puzzles, which is handy for quick tests.
    """
    puzzles = []
    with open(path) as f:
        for line_number, line in enumerate(f, start=1):
            if limit is not None and len(puzzles) >= limit:
                break
            if not line.strip():
                continue
            fields = line.split()
            if len(fields) != 3:
                raise ValueError(f"Line {line_number}: expected 3 fields, got {len(fields)}")
            moves, board, cluster = fields
            try:
                graph = parse_board(board)
            except ValueError as e:
                raise ValueError(f"Line {line_number}: {e}") from e
            # "inf" marks a board with no solution (puzzle_generator.py writes these).
            optimal = math.inf if moves == "inf" else int(moves)
            puzzles.append(Puzzle(optimal, board, int(cluster), graph))
    return puzzles


def parse_board(text: str) -> Graph:
    """Turn a board string (grid or single-line form) into a Graph."""
    rows = _split_rows(text)
    n = len(rows)

    # Group every cell by the character in it.
    cells_by_label: dict[str, list[tuple[int, int]]] = {}
    walls = []
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch in EMPTY_CHARS:
                continue
            if ch == WALL_CHAR:
                walls.append((r, c))
            elif ch.isalpha() and ch.isupper():
                cells_by_label.setdefault(ch, []).append((r, c))
            else:
                raise ValueError(f"Unexpected character {ch!r} at {(r, c)}")

    vehicles = [_build_vehicle(label, cells) for label, cells in cells_by_label.items()]
    # Graph checks the remaining rules (target exists, bounds, overlaps).
    return Graph(n, vehicles, walls)


def parse_file(path: str | Path) -> list[Graph]:
    """
    Read every board in a file. Boards are separated by blank lines, and
    lines starting with '#' are comments.
    """
    boards, current = [], []
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line.startswith("#"):
            continue
        if line:
            current.append(line)
        elif current:
            boards.append(parse_board("\n".join(current)))
            current = []
    if current:
        boards.append(parse_board("\n".join(current)))
    return boards


def board_to_string(graph: Graph) -> str:
    """Write a Graph back out in the grid form, so parse_board can read it."""
    return "\n".join(
        "".join("." if cell is EMPTY else cell for cell in row)
        for row in graph.grid
    )


def _split_rows(text: str) -> list[str]:
    """Return the board as a list of n equal-length rows."""
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]

    # Single-line form: cut it into rows of length sqrt(len).
    if len(lines) == 1:
        flat = lines[0]
        n = math.isqrt(len(flat))
        if n * n != len(flat):
            raise ValueError(f"Single-line board has {len(flat)} characters, not a square number")
        lines = [flat[i:i + n] for i in range(0, len(flat), n)]

    n = len(lines)
    for r, line in enumerate(lines):
        if len(line) != n:
            raise ValueError(f"Row {r} has {len(line)} characters, expected {n}")
    return lines


def _build_vehicle(label: str, cells: list[tuple[int, int]]) -> Vehicle:
    """Work out a vehicle's position, length, and orientation from its cells."""
    cells.sort()
    rows = {r for r, _ in cells}
    cols = {c for _, c in cells}

    # All cells must lie in one row (horizontal) or one column (vertical).
    if len(rows) == 1:
        orientation = HORIZONTAL
        line = sorted(cols)
    elif len(cols) == 1:
        orientation = VERTICAL
        line = sorted(rows)
    else:
        raise ValueError(f"Vehicle {label} is not in a straight line: {cells}")

    # ...with no gaps between them.
    if line != list(range(line[0], line[0] + len(line))):
        raise ValueError(f"Vehicle {label} has a gap: {cells}")

    row, col = cells[0]  # leftmost / topmost cell after sorting
    if len(cells) == 2:
        return Car(label, row, col, orientation)
    if len(cells) == 3:
        return Truck(label, row, col, orientation)
    raise ValueError(f"Vehicle {label} covers {len(cells)} cells; must be 2 (car) or 3 (truck)")
