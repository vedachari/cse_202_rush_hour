# BFS for Rush Hour
#
# Every move costs 1, so the first time BFS reaches a solved board it has
# found a solution with the fewest moves.
#
# Run it through experiments.py from the repo root, e.g.:
#     python experiments.py --algorithms bfs --puzzles 1-10

from collections import deque
from typing import Optional

from src.algorithms.stats import SearchStats
from src.state_space.graph_implementation import Graph, Move

# Maps a board's state_key to how we reached it: (parent_key, move),
# or None for the start board.
Parents = dict[tuple, Optional[tuple[tuple, Move]]]


def bfs(B: Graph, stats: Optional[SearchStats] = None) -> Optional[list[Move]]:
    """
    Return a shortest list of moves that solves board B, or None if there is
    no solution. B is not modified. If `stats` is given, it is filled in with
    how many boards were considered and visited.
    """
    if stats is None:
        stats = SearchStats()
    stats.considered += 1  # the start board
    # if B is already solved, return [].
    if B.is_solved():
        return []

    # set up the queue (a deque of boards, starting with B) and the
    #       parents dict, with B's state_key mapped to None.
    q = deque([B])
    parents: Parents = {B.state_key(): None}


    # while the queue isn't empty:
    #         - pop a board from the left of the queue
    #         - for each move in board.get_valid_moves():
    #             - next_board = board.neighbor(move)
    #             - skip it if its state_key is already in parents
    #             - record parents[next key] = (board's key, move)
    #             - if next_board.is_solved(), return reconstruct_path(...)
    #             - otherwise append next_board to the queue

    while len(q) > 0:
        board = q.popleft()
        stats.visited += 1
        board_key = board.state_key()
        for move in board.get_valid_moves():
            next_board = board.neighbor(move) #gets board with the move applied
            stats.considered += 1
            next_key = next_board.state_key()
            if next_key in parents:
                continue
            else:
                parents[next_key] = (board_key, move)
                if next_board.is_solved():
                    return reconstruct_path(parents, next_key)
                else:
                    q.append(next_board)


    #the queue ran out without reaching a goal, so return None.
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
