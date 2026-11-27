"""
Check that a list of moves really solves a board.

Replays the moves on a copy of the board and checks the output constraints
from the formulation:
  * every move is legal at the moment it is made
  * the board is solved after the last move
  * the board is not solved before the last move, so the final move is the
    target driving to the exit (no extra moves after the puzzle is solved)
"""

from typing import Iterable

from src.state_space.graph_implementation import Graph, Move


def validate_solution(start: Graph, moves: Iterable[Move | tuple]) -> tuple[bool, str]:
    """
    Return (True, "ok") if `moves` solves `start`, otherwise (False, reason).
    `start` is not modified. Moves can be Move objects or plain
    (label, direction, steps) tuples.
    """
    board = start.copy()
    moves = [Move(*m) for m in moves]

    # An empty solution is only correct if the board starts solved.
    if not moves:
        if board.is_solved():
            return True, "ok"
        return False, "No moves given, but the board is not solved"

    for i, move in enumerate(moves, start=1):
        if board.is_solved():
            return False, f"Board was already solved before move {i} of {len(moves)}"
        if not board.is_valid_move(*move):
            return False, f"Move {i} {tuple(move)} is not legal:\n{board}"
        board.apply_move(move)

    if not board.is_solved():
        return False, f"Board is not solved after all {len(moves)} moves:\n{board}"
    return True, "ok"
