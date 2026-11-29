# heuristics to rate game state:
#
# Each h(B) estimates how many moves are still needed to solve B. All three
# never overestimate (they are admissible), so A* with any of them still
# finds optimal solutions.
#
# They are ordered weakest to strongest. For every board,
#     h_blockers(B) <= h_stuck(B) <= h_chain(B) <= true moves left,
# so a stronger one should make A* expand fewer boards.
#
# lower heuristic score = closer to solved

from src.state_space.graph_implementation import Graph


def h_blockers(B: Graph) -> int:
    """
    WEAK. 0 if solved, otherwise 1 + C(B):
      1      for the target's own final move
      + C(B) each blocker has to move at least once, and each move moves
             only one vehicle
    """
    if B.is_solved():
        return 0
    return 1 + B.count_blockers()


def h_stuck(B: Graph) -> int:
    """
    MEDIUM. h_blockers, plus 1 if some blocker can't leave the target's row
    in one slide: a vehicle outside that row has to move first.
    This is added once, not per stuck blocker, because one vehicle might be
    in the way of several blockers.
    """
    if B.is_solved():
        return 0
    h = 1 + B.count_blockers()
    if B.any_blocker_stuck():
        h += 1
    return h


def h_chain(B: Graph) -> int:
    """
    STRONG. h_blockers, plus the largest number of vehicles in the way of
    any single blocker (using that blocker's easier direction).

    For one blocker, every vehicle in the cells it must pass through has to
    move at least once, and none of them is a blocker or the target (they are
    outside the target's row). Different blockers might share the vehicles in
    their way, so we take the max over blockers, not the sum, to stay
    admissible. This is always >= h_stuck's +1, since a stuck blocker has at
    least one vehicle in its way.
    """
    if B.is_solved():
        return 0
    blockers = B.blocking_vehicles()
    h = 1 + len(blockers)
    extra = 0
    for label in blockers:
        in_way = B.vehicles_in_way_of_clearing(label)
        if in_way is not None:  # None only on an unsolvable board
            extra = max(extra, in_way)
    return h + extra


# The heuristic A* uses when none is given.
heuristic = h_stuck


def tie_breaker(B: Graph) -> int:
    """
    Secondary sort key for A*'s priority queue (lower is preferred).
    Only used to choose between boards with the same f = g + h, so it does
    not affect optimality.

    Prefers boards where the blockers have more room to move, then boards
    with more legal moves overall.
    """
    return -(B.count_blocker_moves() * 100 + len(B.get_valid_moves()))
