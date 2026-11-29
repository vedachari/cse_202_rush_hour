# A* for Rush Hour
#
# f(B) = g(B) + h(B)
#   g(B): number of moves taken to reach B from the start
#   h(B): admissible estimate of the moves still needed (see heuristic.py)
#
# Boards are expanded in order of lowest f. Ties are broken by tie_breaker(B),
# which does not affect optimality.
#
# Run it through experiments.py from the repo root, e.g.:
#     python experiments.py --algorithms a_star --puzzles 1-10

import heapq
from itertools import count
from typing import Optional

from src.state_space.graph_implementation import Graph, Move
from src.state_space.heuristic import heuristic, tie_breaker

# Maps a board's state_key to how we reached it: (parent_key, move),
# or None for the start board.
Parents = dict[tuple, Optional[tuple[tuple, Move]]]


def a_star(B: Graph) -> Optional[list[Move]]:
    """
    Return a shortest list of moves that solves board B, or None if there is
    no solution. B is not modified.
    """
    start_key = B.state_key()

    # best_g[key]: fewest moves found so far to reach that board.
    best_g: dict[tuple, int] = {start_key: 0}
    parents: Parents = {start_key: None}

    # Heap entries: (f, tie_breaker, counter, g, key, board).
    # The counter makes every entry unique, so heapq never has to compare
    # two Graph objects when f and tie_breaker are equal.
    counter = count()
    heap = [(heuristic(B), tie_breaker(B), next(counter), 0, start_key, B)]

    while heap:
        _, _, _, g, key, board = heapq.heappop(heap)

        # A cheaper path to this board was found after this entry was pushed,
        # so this entry is out of date. Skip it.
        if g > best_g[key]:
            continue

        # Goal test when a board is POPPED, not when it's generated: only
        # then is g guaranteed to be the fewest moves to reach it.
        if board.is_solved():
            return reconstruct_path(parents, key)

        for move in board.get_valid_moves():
            next_board = board.neighbor(move)
            next_key = next_board.state_key()
            next_g = g + 1

            # Only keep this path if it's the first or the cheapest way
            # we've reached next_board.
            if next_g >= best_g.get(next_key, float("inf")):
                continue

            best_g[next_key] = next_g
            parents[next_key] = (key, move)
            f = next_g + heuristic(next_board)
            heapq.heappush(heap, (f, tie_breaker(next_board), next(counter),
                                  next_g, next_key, next_board))

    # The heap ran out without reaching a goal, so there is no solution.
    return None


def reconstruct_path(parents: Parents, goal_key: tuple) -> list[Move]:
    """Follow parent pointers back from the goal and return the moves in order."""
    # start at goal_key and keep looking up parents[key] until it is None,
    #       collecting each move. Then reverse the list so it runs start -> goal.
    moves = []
    while parents[goal_key] is not None:
        moves.append(parents[goal_key][1])
        goal_key = parents[goal_key][0]
    moves.reverse()
    return moves
