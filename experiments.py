"""
Run search algorithms on puzzles from the Rush Hour database and summarize
the results.

Run from the repo root:
    python experiments.py                              # BFS on all 1,000 puzzles
    python experiments.py --puzzles 1-10               # puzzles 1 to 10
    python experiments.py --puzzles 1,5,20-25          # a mix of single puzzles and ranges
    python experiments.py --algorithms bfs --top 20    # show the 20 hardest boards
    python experiments.py --algorithms all --puzzles 1-50   # BFS vs A* with each heuristic
    python experiments.py --database other_file.txt    # a different database file

Puzzles are numbered by their line in the database file, starting at 1.
"""

import argparse
import math
import time
from functools import partial
from pathlib import Path
from typing import Callable, NamedTuple, Optional

from src.algorithms.A_star import a_star
from src.algorithms.BFS import bfs
from src.algorithms.stats import SearchStats
from src.state_space.graph_implementation import Graph, Move
from src.state_space.heuristic import h_blockers, h_chain, h_stuck
from src.state_space.parser import DATABASE_PATH, Puzzle, load_database
from src.state_space.validator import validate_solution

# Every solver takes a board and a SearchStats to fill in, and returns a list
# of moves (or None if it finds no solution).
SOLVERS: dict[str, Callable[[Graph, SearchStats], Optional[list[Move]]]] = {
    "bfs": bfs,
    # A* with each heuristic, weakest to strongest (see heuristic.py).
    "astar_blockers": partial(a_star, h=h_blockers),
    "astar_stuck": partial(a_star, h=h_stuck),
    "astar_chain": partial(a_star, h=h_chain),
}


class Result(NamedTuple):
    """The outcome of running one algorithm on one puzzle."""
    algorithm: str
    number: int           # puzzle number (line in the database file)
    puzzle: Puzzle
    moves: Optional[int]  # length of the solution, or None if none was found
    valid: bool           # did the solution pass validate_solution?
    reason: str           # validator message (useful when valid is False)
    seconds: float        # time the solver took
    solution: Optional[list[Move]] = None  # the moves the solver returned
    considered: int = 0   # boards generated during the search
    visited: int = 0      # boards expanded during the search

    @property
    def optimal(self) -> bool:
        return self.valid and self.moves == self.puzzle.optimal_moves

    @property
    def confirmed_unsolvable(self) -> bool:
        """The board has no solution (optimal_moves is inf) and the solver found none."""
        return self.moves is None and self.puzzle.optimal_moves == math.inf

    @property
    def correct(self) -> bool:
        """The solver gave the right answer: an optimal solution, or none for an unsolvable board."""
        return self.optimal or self.confirmed_unsolvable


# ---------------------------------------------------------------------- #
# Choosing puzzles
# ---------------------------------------------------------------------- #
def parse_selection(text: str, total: int) -> list[int]:
    """
    Turn a selection like "all", "7", or "1-10,15,20-22" into a sorted list
    of puzzle numbers between 1 and `total`.
    """
    if text.strip().lower() == "all":
        return list(range(1, total + 1))

    numbers = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, hi = (int(x) for x in part.split("-", 1))
        else:
            lo = hi = int(part)
        if lo > hi:
            raise ValueError(f"Range {part!r} goes backwards")
        if lo < 1 or hi > total:
            raise ValueError(f"Puzzle numbers must be between 1 and {total}, got {part!r}")
        numbers.update(range(lo, hi + 1))
    if not numbers:
        raise ValueError("No puzzles selected")
    return sorted(numbers)


# ---------------------------------------------------------------------- #
# Running
# ---------------------------------------------------------------------- #
def run_one(algorithm: str, number: int, puzzle: Puzzle) -> Result:
    """Run one solver on one puzzle, time it, and check its answer."""
    solver = SOLVERS[algorithm]
    stats = SearchStats()
    start = time.perf_counter()
    moves = solver(puzzle.graph, stats)
    seconds = time.perf_counter() - start

    if moves is None:
        return Result(algorithm, number, puzzle, None, False, "no solution found", seconds,
                      None, stats.considered, stats.visited)
    valid, reason = validate_solution(puzzle.graph, moves)
    return Result(algorithm, number, puzzle, len(moves), valid, reason, seconds, moves,
                  stats.considered, stats.visited)


def run_all(algorithms: list[str], selected: list[tuple[int, Puzzle]],
            verbose: bool = True) -> list[Result]:
    """Run every chosen algorithm on every chosen puzzle."""
    results = []
    for algorithm in algorithms:
        if verbose:
            print(f"\n=== {algorithm.upper()} on {len(selected)} puzzle(s) ===")
        for number, puzzle in selected:
            result = run_one(algorithm, number, puzzle)
            results.append(result)
            if verbose:
                print(_one_line(result))
    return results


def _one_line(r: Result) -> str:
    """A short progress line for one result."""
    if r.confirmed_unsolvable:
        status = "ok (unsolvable)"
    elif r.moves is None:
        status = "NO SOLUTION"
    elif not r.valid:
        status = "INVALID"
    elif r.optimal:
        status = "ok"
    else:
        status = f"DIFFERS by {r.moves - r.puzzle.optimal_moves:+}"
    moves = "-" if r.moves is None else r.moves
    return (f"  #{r.number:<4} {moves:>3} moves (expected {r.puzzle.optimal_moves:>2})"
            f"  {r.seconds:7.3f}s  considered {r.considered:>7}  visited {r.visited:>7}"
            f"  {status}")


# ---------------------------------------------------------------------- #
# Summary
# ---------------------------------------------------------------------- #
def print_summary(results: list[Result], top: int) -> None:
    """Print the end-of-run report for each algorithm."""
    for algorithm in dict.fromkeys(r.algorithm for r in results):
        rs = [r for r in results if r.algorithm == algorithm]
        solved = [r for r in rs if r.valid]
        optimal = [r for r in solved if r.optimal]
        differs = [r for r in solved if not r.optimal]
        unsolvable = [r for r in rs if r.confirmed_unsolvable]
        failed = [r for r in rs if not r.valid and not r.confirmed_unsolvable]
        total_time = sum(r.seconds for r in rs)

        print(f"\n{'=' * 60}\nSUMMARY: {algorithm.upper()}\n{'=' * 60}")
        print(f"Puzzles run:        {len(rs)}")
        print(f"Solved (valid):     {len(solved)}")
        print(f"Optimal:            {len(optimal)}")
        print(f"Differs from input: {len(differs)}")
        print(f"Unsolvable (no solution, as expected): {len(unsolvable)}")
        print(f"Failed / invalid:   {len(failed)}")
        print(f"Total time:         {total_time:.2f}s "
              f"(mean {total_time / len(rs):.3f}s per puzzle)")
        total_considered = sum(r.considered for r in rs)
        total_visited = sum(r.visited for r in rs)
        print(f"Boards considered:  {total_considered} "
              f"(mean {total_considered / len(rs):.1f} per puzzle)")
        print(f"Boards visited:     {total_visited} "
              f"(mean {total_visited / len(rs):.1f} per puzzle)")

        # Boards whose solution length is not the database's listed count.
        if differs:
            print("\nBoards that differ from the database's move count:")
            for r in sorted(differs, key=lambda r: r.number):
                print(f"  #{r.number:<4} found {r.moves}, expected {r.puzzle.optimal_moves} "
                      f"({r.moves - r.puzzle.optimal_moves:+})  {r.puzzle.board}")

        # Boards with no solution or a solution that failed validation.
        if failed:
            print("\nBoards with no valid solution:")
            for r in sorted(failed, key=lambda r: r.number):
                print(f"  #{r.number:<4} {r.reason.splitlines()[0]}  {r.puzzle.board}")

        # Hardest boards: the longest solutions found, ties broken by time.
        if solved:
            hardest = sorted(solved, key=lambda r: (-r.moves, -r.seconds))[:top]
            print(f"\nHardest {len(hardest)} board(s) by number of moves:")
            for r in hardest:
                print(f"\n  #{r.number}: {r.moves} moves, {r.seconds:.3f}s, "
                      f"{r.considered} considered, {r.visited} visited, "
                      f"{len(r.puzzle.graph.vehicles)} vehicles, "
                      f"{len(r.puzzle.graph.walls)} wall(s)")
                for line in str(r.puzzle.graph).splitlines():
                    print(f"    {line}")

            slowest = max(solved, key=lambda r: r.seconds)
            print(f"\nSlowest board: #{slowest.number} ({slowest.seconds:.3f}s, "
                  f"{slowest.moves} moves)")

    # When more than one algorithm ran, compare them side by side.
    algorithms = list(dict.fromkeys(r.algorithm for r in results))
    if len(algorithms) > 1:
        print(f"\n{'=' * 60}\nCOMPARISON\n{'=' * 60}")
        print(f"{'algorithm':<16}{'solved':>8}{'optimal':>9}{'unsolvable':>12}{'mean moves':>12}{'total s':>10}"
              f"{'mean considered':>17}{'mean visited':>14}")
        for algorithm in algorithms:
            rs = [r for r in results if r.algorithm == algorithm]
            solved = [r for r in rs if r.valid]
            mean = sum(r.moves for r in solved) / len(solved) if solved else 0
            print(f"{algorithm:<16}{len(solved):>8}{sum(r.optimal for r in rs):>9}"
                  f"{sum(r.confirmed_unsolvable for r in rs):>12}{mean:>12.1f}{sum(r.seconds for r in rs):>10.2f}"
                  f"{sum(r.considered for r in rs) / len(rs):>17.1f}"
                  f"{sum(r.visited for r in rs) / len(rs):>14.1f}")


# ---------------------------------------------------------------------- #
# Mismatches (results that aren't a valid optimal solution)
# ---------------------------------------------------------------------- #
def format_moves(moves: Optional[list[Move]]) -> str:
    """Write moves compactly, e.g. "B+2 A-1" (label, direction, steps)."""
    if moves is None:
        return "(none)"
    if not moves:
        return "(already solved)"
    return " ".join(f"{m.label}{'+' if m.direction == 1 else '-'}{m.steps}" for m in moves)


def describe_mismatch(r: Result) -> str:
    """A multi-line description of one mismatched result: board, counts, moves."""
    found = "no solution" if r.moves is None else f"{r.moves} moves"
    lines = [f"[{r.algorithm}] puzzle #{r.number}: found {found}, "
             f"expected {r.puzzle.optimal_moves}"]
    if not r.valid:
        lines.append(f"  validator: {r.reason.splitlines()[0]}")
    lines.append(f"  boards considered: {r.considered}, visited: {r.visited}")
    lines.append(f"  board string: {r.puzzle.board}")
    lines.extend(f"    {line}" for line in str(r.puzzle.graph).splitlines())
    lines.append(f"  solution: {format_moves(r.solution)}")
    return "\n".join(lines)


def report_mismatches(results: list[Result], path: Path, show: int) -> None:
    """
    Save every result that isn't a valid optimal solution to `path`, and
    print the first `show` of them so they can be compared by eye.
    """
    mismatches = sorted((r for r in results if not r.correct),
                        key=lambda r: (r.algorithm, r.number))
    print(f"\n{'=' * 60}\nMISMATCHES\n{'=' * 60}")
    if not mismatches:
        print("Every solution matched the database's optimal move count.")
        return

    path.write_text("\n\n".join(describe_mismatch(r) for r in mismatches) + "\n")
    print(f"{len(mismatches)} mismatch(es) saved to {path}")
    for r in mismatches[:show]:
        print()
        print(describe_mismatch(r))


# ---------------------------------------------------------------------- #
# Command line
# ---------------------------------------------------------------------- #
def main() -> None:
    parser = argparse.ArgumentParser(description="Run Rush Hour solvers on the puzzle database.")
    parser.add_argument("--algorithms", nargs="+", default=["bfs"],
                        choices=["all"] + list(SOLVERS),
                        help='which solvers to run, or "all" (default: bfs)')
    parser.add_argument("--puzzles", default="all",
                        help='which puzzles to run: "all" (default), or numbers and '
                             'ranges like "1-10,15"')
    parser.add_argument("--top", type=int, default=10,
                        help="how many of the hardest boards to show (default: 10)")
    parser.add_argument("--database", default=str(DATABASE_PATH),
                        help="path to the database file (default: rush1000.txt)")
    parser.add_argument("--quiet", action="store_true",
                        help="only print the summary, not a line per puzzle")
    parser.add_argument("--mismatch-file", default="mismatches.txt",
                        help="where to save boards that don't match the optimal "
                             "move count (default: mismatches.txt)")
    parser.add_argument("--show", type=int, default=2,
                        help="how many mismatched boards to print (default: 2)")
    args = parser.parse_args()
    if "all" in args.algorithms:
        args.algorithms = list(SOLVERS)

    puzzles = load_database(args.database)
    try:
        numbers = parse_selection(args.puzzles, len(puzzles))
    except ValueError as e:
        parser.error(f"--puzzles: {e}")
    selected = [(n, puzzles[n - 1]) for n in numbers]

    results = run_all(args.algorithms, selected, verbose=not args.quiet)
    print_summary(results, args.top)
    report_mismatches(results, Path(args.mismatch_file), args.show)


if __name__ == "__main__":
    main()
