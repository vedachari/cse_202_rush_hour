# generates random puzzles
#
# walls:
#   no:  12 vehicles
#   one: 12 vehicles + 1 wall
#   two: 12 vehicles + 2 walls
#
# (The 12 includes the target car A. Each other vehicle is a car or, with
# probability TRUCK_PROBABILITY, a truck.)
#
# output: one line per puzzle in the same format as rush1000.txt,
#     <optimal moves> <board> <boards reachable>
# where <board> is the single-line 6 x 6 grid:
#     'A' target, 'B'.. other vehicles, 'o' empty, 'x' wall
# so experiments.py can load the file with --database.
#
# Every board is solved with BFS to get its optimal moves. Boards with no
# solution are kept, with "inf" as their optimal moves, so their reachable
# board count can be compared with the solvable ones.
#
# Run from the repo root:
#     python src/puzzle_generator/puzzle_generator.py --walls two --count 20 --out two_walls.txt
#     python experiments.py --database two_walls.txt --algorithms all

import argparse
import random
import sys
from collections import deque
from pathlib import Path

# Let this file be run directly: put the repo root on the import path so the
# src.* imports work.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.algorithms.BFS import bfs
from src.state_space.graph_implementation import TARGET_LABEL, Graph
from src.state_space.parser import parse_board
from src.state_space.vehicle import HORIZONTAL, VERTICAL

N = 6
TARGET_ROW = 2          # the exit is on the right edge of this row
NUM_VEHICLES = 12       # including the target
TRUCK_PROBABILITY = 0.25
WALL_COUNTS = {"no": 0, "one": 1, "two": 2}

EMPTY_CHAR = "o"
WALL_CHAR = "x"

# Labels for the non-target vehicles. 'X' is skipped because Vehicle reserves
# it ('x' marks walls).
OTHER_LABELS = "BCDEFGHIJKLM"

# How many times to try placing one vehicle before starting the board over.
PLACEMENT_TRIES = 100


def random_board(num_walls: int, rng: random.Random):
    """
    Place the target, the walls, and the other vehicles at random.
    Returns the single-line board string, or None if some vehicle couldn't
    be placed (the caller just tries again).
    """
    grid = [[EMPTY_CHAR] * N for _ in range(N)]

    # Target car: horizontal, in the exit row, not already at the exit.
    col = rng.randint(0, N - 3)
    grid[TARGET_ROW][col] = grid[TARGET_ROW][col + 1] = TARGET_LABEL

    # Walls go anywhere empty except the target's row: a wall in front of
    # the target would make the board unsolvable.
    open_cells = [(r, c) for r in range(N) for c in range(N)
                  if r != TARGET_ROW and grid[r][c] == EMPTY_CHAR]
    for (r, c) in rng.sample(open_cells, num_walls):
        grid[r][c] = WALL_CHAR

    for label in OTHER_LABELS[:NUM_VEHICLES - 1]:
        length = 3 if rng.random() < TRUCK_PROBABILITY else 2
        for _ in range(PLACEMENT_TRIES):
            orientation = rng.choice((HORIZONTAL, VERTICAL))
            if orientation == HORIZONTAL:
                r = rng.randrange(N)
                # A horizontal vehicle in the target's row could never get
                # out of the way, so don't put one there.
                if r == TARGET_ROW:
                    continue
                c = rng.randint(0, N - length)
                cells = [(r, c + k) for k in range(length)]
            else:
                r = rng.randint(0, N - length)
                c = rng.randrange(N)
                cells = [(r + k, c) for k in range(length)]
            if all(grid[rr][cc] == EMPTY_CHAR for (rr, cc) in cells):
                for (rr, cc) in cells:
                    grid[rr][cc] = label
                break
        else:
            return None  # no room found for this vehicle

    return "".join("".join(row) for row in grid)


def count_reachable(B: Graph) -> int:
    """Number of distinct boards reachable from B (including B itself)."""
    seen = {B.state_key()}
    q = deque([B])
    while q:
        board = q.popleft()
        for move in board.get_valid_moves():
            nxt = board.neighbor(move)
            key = nxt.state_key()
            if key not in seen:
                seen.add(key)
                q.append(nxt)
    return len(seen)


def generate_line(num_walls: int, rng: random.Random) -> str:
    """
    Generate one random board and return its database line. The optimal
    moves are "inf" if the board has no solution.
    """
    board = None
    while board is None:  # retry until every vehicle fits
        board = random_board(num_walls, rng)
    graph = parse_board(board)
    solution = bfs(graph)
    moves = "inf" if solution is None else len(solution)
    return f"{moves} {board} {count_reachable(graph)}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate random Rush Hour puzzles.")
    parser.add_argument("--walls", choices=list(WALL_COUNTS), default="no",
                        help="how many walls each board gets (default: no)")
    parser.add_argument("--count", type=int, default=1, help="how many puzzles (default: 1)")
    parser.add_argument("--seed", type=int, default=None,
                        help="random seed, for repeatable output")
    parser.add_argument("--out", default=None,
                        help="file to write; prints to the screen if omitted")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    lines = [generate_line(WALL_COUNTS[args.walls], rng) for _ in range(args.count)]

    if args.out:
        with open(args.out, "w") as f:
            f.write("\n".join(lines) + "\n")
        print(f"Wrote {len(lines)} puzzle(s) with {args.walls} walls to {args.out}")
    else:
        print("\n".join(lines))


if __name__ == "__main__":
    main()
