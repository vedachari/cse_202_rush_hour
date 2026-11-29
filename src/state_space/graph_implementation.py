"""
Board (graph) representation for the Rush Hour solver.

Conventions:
  * The board is n x n. Cells are (row, col), 0-indexed, 
        with (0, 0) at the top-left.
  * The target vehicle is labeled 'A'. It is a horizontal car, and the exit is
        at the right edge of the target's row.
  * Walls are fixed cells that no vehicle can enter or pass through.
  * A move is (label, direction, steps) = (v_k, d, s):
        direction = +1 -> right (H) or down (V)
        direction = -1 -> left  (H) or up   (V)
        steps     >= 1 -> how many cells the vehicle slides in one move
  * The board is solved when the target touches the right edge, i.e. its
    column is n - 2. The target's final slide to the edge counts as a move.
"""

from typing import Iterable, NamedTuple, Optional

from src.state_space.vehicle import Vehicle

EMPTY = None
WALL = "x"

# Label of the vehicle that has to reach the exit.
TARGET_LABEL = "A"


class Move(NamedTuple):
    """One move m_i = (v_k, d, s). A NamedTuple is hashable and prints nicely."""
    label: str      # which vehicle moves
    direction: int  # +1 or -1 along the vehicle's orientation
    steps: int      # number of cells moved (>= 1)


class Graph:
    """
    One Rush Hour board configuration.

    Data kept in sync at all times:
      self.vehicles : dict label -> Vehicle (the source of truth for positions)
      self.grid     : n x n list of lists. Each cell is EMPTY, WALL, or the
                      label of the vehicle covering it. This is a lookup
                      table so "is this cell free?" is O(1) instead of
                      looping over every vehicle.
      self.walls    : frozenset of wall cells (never changes)
    """

    def __init__(self, n: int, vehicles: Iterable[Vehicle],
                 walls: Iterable[tuple[int, int]] = ()):
        if n < 2:
            raise ValueError(f"Board size n must be at least 2, got {n}")
        self.n = n
        # Walls never move, so a frozenset is safe to share between copies.
        self.walls: frozenset[tuple[int, int]] = frozenset(walls)
        self.vehicles: dict[str, Vehicle] = {}
        self.grid: list[list[Optional[str]]] = []
        self.initialize(vehicles)

    # ================================================================== #
    # Setup
    # ================================================================== #
    def initialize(self, vehicles: Iterable[Vehicle]) -> None:
        """
        Place the vehicles (and walls) on an empty board, checking every
        input constraint from the formulation:
          * labels are unique and a target 'A' exists
          * the target is a horizontal car (length 2)
          * every wall and every vehicle lies fully inside the board
          * no vehicle overlaps another vehicle or a wall
        (Contiguity is automatic: Vehicle.cells() always produces l_k
        consecutive cells along the orientation.)

        Raises ValueError with a specific message on the first problem found.
        Can also be called again to reset the board with a new set of vehicles.
        """
        # Start from an empty grid, then put the walls in.
        self.grid = [[EMPTY] * self.n for _ in range(self.n)]
        self.vehicles = {}

        for (r, c) in self.walls:
            if not self.in_bounds(r, c):
                raise ValueError(f"Wall at {(r, c)} is outside the {self.n}x{self.n} board")
            self.grid[r][c] = WALL

        # Place each vehicle cell by cell, refusing anything that is off the
        # board or already taken.
        for vehicle in vehicles:
            if vehicle.label in self.vehicles:
                raise ValueError(f"Duplicate vehicle label {vehicle.label!r}")
            for (r, c) in vehicle.cells():
                if not self.in_bounds(r, c):
                    raise ValueError(f"Vehicle {vehicle.label} covers {(r, c)}, "
                                     f"which is outside the board")
                occupant = self.grid[r][c]
                if occupant == WALL:
                    raise ValueError(f"Vehicle {vehicle.label} overlaps a wall at {(r, c)}")
                if occupant is not EMPTY:
                    raise ValueError(f"Vehicle {vehicle.label} overlaps vehicle "
                                     f"{occupant} at {(r, c)}")
                self.grid[r][c] = vehicle.label
            self.vehicles[vehicle.label] = vehicle

        # Target-specific rules.
        target = self.vehicles.get(TARGET_LABEL)
        if target is None:
            raise ValueError(f"No target vehicle labeled {TARGET_LABEL!r}")
        if not target.is_horizontal:
            raise ValueError("The target vehicle must be horizontal")
        if target.length != 2:
            raise ValueError("The target vehicle must be a car (length 2)")

    # ================================================================== #
    # Small helpers
    # ================================================================== #
    def in_bounds(self, row: int, col: int) -> bool:
        """True if (row, col) is on the board."""
        return 0 <= row < self.n and 0 <= col < self.n

    def is_empty(self, row: int, col: int) -> bool:
        """True if (row, col) is on the board and holds no vehicle or wall."""
        return self.in_bounds(row, col) and self.grid[row][col] is EMPTY

    @property
    def target(self) -> Vehicle:
        return self.vehicles[TARGET_LABEL]

    def _swept_cells(self, vehicle: Vehicle, direction: int, steps: int) -> list[tuple[int, int]]:
        """
        The cells a vehicle passes over (and ends on) when it slides `steps`
        cells in `direction`. These are exactly the cells that must be empty
        for the move to be legal. Cells the vehicle already covers are not
        included: it is allowed to slide over its own old position.

        Example: a horizontal car at columns 1-2 moving +1 by 2 sweeps
        columns 3 and 4. Moving -1 by 1 sweeps column 0.
        """
        # The cell just past the vehicle's front edge in the chosen direction.
        if direction == 1:
            start = vehicle.axis_position + vehicle.length   # one past the far end
        else:
            start = vehicle.axis_position - 1                 # one before the near end
        offsets = [start + direction * k for k in range(steps)]

        if vehicle.is_horizontal:
            return [(vehicle.row, c) for c in offsets]
        return [(r, vehicle.col) for r in offsets]

    # ================================================================== #
    # Moves
    # ================================================================== #
    def is_valid_move(self, label: str, direction: int, steps: int) -> bool:
        """
        Check a move WITHOUT changing the board. A move is valid when:
          * the vehicle exists,
          * direction is +1 or -1 and steps is a positive integer,
          * every cell the vehicle sweeps through is on the board and empty
            (no vehicle and no wall).
        Because vehicles only slide along their orientation, checking the
        swept cells also covers "can't pass through another vehicle".
        """
        vehicle = self.vehicles.get(label)
        if vehicle is None:
            return False
        if direction not in (1, -1):
            return False
        if not isinstance(steps, int) or steps < 1:
            return False
        return all(self.is_empty(r, c) for (r, c) in self._swept_cells(vehicle, direction, steps))

    def move_vehicle(self, label: str, direction: int, steps: int) -> None:
        """
        Apply a move, updating both the vehicle's position and the grid.
        Raises ValueError if the move is not valid, so the board can never be
        put into an illegal state.
        """
        if not self.is_valid_move(label, direction, steps):
            raise ValueError(f"Invalid move {Move(label, direction, steps)}")

        vehicle = self.vehicles[label]
        # Clear the old cells, move, then mark the new cells. Doing it in this
        # order handles the overlap between old and new positions correctly.
        for (r, c) in vehicle.cells():
            self.grid[r][c] = EMPTY
        vehicle.shift(direction, steps)
        for (r, c) in vehicle.cells():
            self.grid[r][c] = label

    def apply_move(self, move: Move) -> None:
        """Convenience wrapper so a Move tuple can be passed directly."""
        self.move_vehicle(move.label, move.direction, move.steps)

    def get_valid_moves(self) -> list[Move]:
        """
        The move generator: every legal move from this configuration
        (the node's outgoing edges in the search graph).

        For each vehicle and each direction, walk outward one cell at a time.
        Every empty cell reached gives one more legal move (steps = 1, 2, ...).
        Stop at the first cell that is off the board, a wall, or a vehicle.
        This costs O(number of vehicles * n) per board.
        """
        moves = []
        for label in self.vehicles:
            moves.extend(self.vehicle_moves(label))
        return moves

    def vehicle_moves(self, label: str) -> list[Move]:
        """
        Every legal move for ONE vehicle.

        For each direction, walk outward one cell at a time. Every empty cell
        reached gives one more legal move (steps = 1, 2, ...). Stop at the
        first cell that is off the board, a wall, or a vehicle. O(n).
        """
        vehicle = self.vehicles[label]
        moves = []
        for direction in (1, -1):
            steps = 1
            while True:
                # Only the newest swept cell needs checking: the earlier
                # ones were already confirmed empty in previous loops.
                (r, c) = self._swept_cells(vehicle, direction, steps)[-1]
                if not self.is_empty(r, c):
                    break
                moves.append(Move(label, direction, steps))
                steps += 1
        return moves

    # ================================================================== #
    # Goal test and heuristic inputs
    # ================================================================== #
    def is_solved(self) -> bool:
        """
        Goal test: the target touches the right edge
        (column n - length, i.e. columns 4-5 on a 6x6 board).
        """
        return self.target.col == self.n - self.target.length

    def target_path(self) -> list[tuple[int, int]]:
        """R(v_r): the cells between the target's front and the exit."""
        target = self.target
        return [(target.row, c) for c in range(target.col + target.length, self.n)]

    def blocking_vehicles(self) -> list[str]:
        """
        Labels of vehicles sitting in the target's path, in order from the
        target to the exit. len() of this is C(B) from the formulation.
        Walls are not vehicles, so they are not counted here.
        """
        blockers = []
        for (r, c) in self.target_path():
            occupant = self.grid[r][c]
            if occupant not in (EMPTY, WALL) and occupant not in blockers:
                blockers.append(occupant)
        return blockers

    def count_blockers(self) -> int:
        """C(B): the number of distinct vehicles directly blocking the target."""
        return len(self.blocking_vehicles())

    def blocker_moves(self) -> dict[str, int]:
        """
        For each vehicle blocking the target, how many legal moves it has
        right now. A blocker with 0 moves is stuck: something else has to
        move before it can clear the path.
        """
        return {label: len(self.vehicle_moves(label)) for label in self.blocking_vehicles()}

    def count_blocker_moves(self) -> int:
        """Total number of legal moves across all blocking vehicles."""
        return sum(self.blocker_moves().values())

    def count_stuck_blockers(self) -> int:
        """Number of blocking vehicles that currently have no legal move."""
        return sum(1 for count in self.blocker_moves().values() if count == 0)

    def can_clear_target_row(self, label: str) -> bool:
        """
        True if vehicle `label` can leave the target's row in ONE move
        (sliding up or down far enough that no cell is left in that row).

        A horizontal vehicle in the target's row can never leave it, so this
        returns False for one.
        """
        vehicle = self.vehicles[label]
        if vehicle.is_horizontal:
            return False
        target_row = self.target.row
        top = vehicle.row
        bottom = vehicle.row + vehicle.length - 1
        if not (top <= target_row <= bottom):
            return True  # not in the target's row at all
        down_steps = target_row - top + 1   # new top lands just below the row
        up_steps = bottom - target_row + 1  # new bottom lands just above the row
        return (self.is_valid_move(label, 1, down_steps) or
                self.is_valid_move(label, -1, up_steps))

    def any_blocker_stuck(self) -> bool:
        """True if some blocker cannot clear the target's row in one move."""
        return any(not self.can_clear_target_row(label) for label in self.blocking_vehicles())

    def vehicles_in_way_of_clearing(self, label: str) -> Optional[int]:
        """
        For a vertical blocker: the fewest distinct vehicles that are sitting
        in the cells it has to pass through to get out of the target's row,
        taking the better of up or down. Each of those vehicles has to move at
        least once before the blocker can get out that way.

        Returns None if neither direction is possible (a wall or the board
        edge is in the way both ways), and 0 if the blocker can already clear
        the row in one slide.
        """
        vehicle = self.vehicles[label]
        if vehicle.is_horizontal:
            return None  # can never leave the target's row
        target_row = self.target.row
        top = vehicle.row
        bottom = vehicle.row + vehicle.length - 1
        if not (top <= target_row <= bottom):
            return 0
        down_steps = target_row - top + 1
        up_steps = bottom - target_row + 1

        best = None
        for direction, steps in ((1, down_steps), (-1, up_steps)):
            in_way = set()
            possible = True
            for (r, c) in self._swept_cells(vehicle, direction, steps):
                if not self.in_bounds(r, c) or self.grid[r][c] == WALL:
                    possible = False
                    break
                if self.grid[r][c] is not EMPTY:
                    in_way.add(self.grid[r][c])
            if possible and (best is None or len(in_way) < best):
                best = len(in_way)
        return best

    # ================================================================== #
    # Search support
    # ================================================================== #
    def state_key(self) -> tuple[int, ...]:
        """
        A compact, hashable description of this configuration, for the
        visited set.

        Lengths, orientations, and walls never change, so the only thing that
        differs between configurations of the same puzzle is each vehicle's
        position along its axis. Labels are sorted so the order is always the
        same. Only compare keys from the same starting puzzle.
        """
        return tuple(self.vehicles[label].axis_position for label in sorted(self.vehicles))

    def copy(self) -> "Graph":
        """
        Return an independent copy of this board. Search algorithms copy a
        board and then apply a move to make each neighbor, leaving the
        original unchanged.

        This skips re-validation: the current board is already valid, so the
        copy is too.
        """
        new = Graph.__new__(Graph)
        new.n = self.n
        new.walls = self.walls  # immutable, safe to share
        new.vehicles = {label: v.copy() for label, v in self.vehicles.items()}
        new.grid = [row[:] for row in self.grid]
        return new

    def neighbor(self, move: Move) -> "Graph":
        """Return a copy of this board with `move` applied (self is unchanged)."""
        new = self.copy()
        new.apply_move(move)
        return new

    # ================================================================== #
    # Display
    # ================================================================== #
    def __str__(self) -> str:
        """
        Draw the board in the README's puzzle file format: '.' for empty,
        'x' for walls, letters for vehicles. "<- exit" is printed beside the
        target's row.
        """
        lines = []
        for r in range(self.n):
            row = "".join("." if cell is EMPTY else cell for cell in self.grid[r])
            if r == self.target.row:
                row += " <- exit"
            lines.append(row)
        return "\n".join(lines)

    def __repr__(self) -> str:
        return f"Graph(n={self.n}, vehicles={list(self.vehicles.values())}, walls={sorted(self.walls)})"
