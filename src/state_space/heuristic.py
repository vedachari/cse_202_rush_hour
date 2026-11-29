# heuristic to rate game state:
#
# h(B) estimates how many moves are still needed to solve B. It never
# overestimates (it is admissible), so A* using it still finds optimal
# solutions.
#
# lower heuristic score = closer to solved

from src.state_space.graph_implementation import Graph


def heuristic(B: Graph) -> int:
    """
    Lower bound on the number of moves left to solve board B.

      0                 if B is solved
      1                 for the target's own final move
      + C(B)            each blocker has to move at least once, and each move
                        moves only one vehicle
      + 1               if some blocker can't leave the target's row in one
                        slide: a vehicle outside that row must move first.
                        This is added once, not per stuck blocker, because one
                        vehicle might be in the way of several blockers.
    """
    if B.is_solved():
        return 0

    h = 1 + B.count_blockers()

    if B.any_blocker_stuck():
        h += 1

    return h


def tie_breaker(B: Graph) -> int:
    """
    Secondary sort key for A*'s priority queue (lower is preferred).
    Only used to choose between boards with the same f = g + h, so it does
    not affect optimality.

    Prefers boards where the blockers have more room to move, then boards
    with more legal moves overall.
    """
    return -(B.count_blocker_moves() * 100 + len(B.get_valid_moves()))
