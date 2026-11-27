"""
Vehicle definitions for the Rush Hour solver.

Each vehicle matches the tuple v_k = (p_k, l_k, o_k) from the formulation:
    p_k = (row, col)  starting position: the leftmost cell of a horizontal
                      vehicle or the topmost cell of a vertical one
                      (0-indexed, (0, 0) is the top-left corner of the board)
    l_k in {2, 3}     length: 2 for a car, 3 for a truck
    o_k in {H, V}     orientation: horizontal or vertical

A vehicle only knows about itself (where it is and which cells it covers).
Whether a move is legal depends on the rest of the board, so that check
lives in Graph, not here.
"""

import copy

# Orientation constants. Plain strings keep printed output readable.
HORIZONTAL = "H"
VERTICAL = "V"


class Vehicle:
    """A single vehicle on the board, identified by a one-letter label."""

    def __init__(self, label: str, row: int, col: int, length: int, orientation: str):
        # Check the inputs early so bad puzzle data fails with a clear message
        # here, not as a strange error during search.
        if not (isinstance(label, str) and len(label) == 1 and label.isalpha() and label.isupper()):
            raise ValueError(f"Vehicle label must be a single uppercase letter, got {label!r}")
        if label == "X":
            # 'x' marks walls in the puzzle file format. Banning 'X' as a
            # label avoids confusion between a vehicle and a wall.
            raise ValueError("Label 'X' is reserved (walls are written as 'x')")
        if length not in (2, 3):
            raise ValueError(f"Vehicle {label}: length must be 2 (car) or 3 (truck), got {length}")
        if orientation not in (HORIZONTAL, VERTICAL):
            raise ValueError(f"Vehicle {label}: orientation must be 'H' or 'V', got {orientation!r}")

        self.label = label
        self.row = row                  # i_k
        self.col = col                  # j_k
        self.length = length            # l_k (never changes)
        self.orientation = orientation  # o_k (never changes)

    # ------------------------------------------------------------------ #
    # Basic properties
    # ------------------------------------------------------------------ #
    @property
    def is_horizontal(self) -> bool:
        return self.orientation == HORIZONTAL

    @property
    def position(self) -> tuple[int, int]:
        """p_k = (row, col) of the vehicle's leftmost or topmost cell."""
        return (self.row, self.col)

    @property
    def axis_position(self) -> int:
        """
        The only coordinate that can change when this vehicle moves.

        A horizontal vehicle only slides left or right, so only its column
        changes. A vertical vehicle only slides up or down, so only its row
        changes. Storing this one number per vehicle is enough to describe a
        whole board state.
        """
        return self.col if self.is_horizontal else self.row

    def cells(self) -> list[tuple[int, int]]:
        """
        P_k: every (row, col) cell this vehicle covers.

        Horizontal: (i, j), (i, j+1), ..., (i, j+l-1)
        Vertical:   (i, j), (i+1, j), ..., (i+l-1, j)
        """
        if self.is_horizontal:
            return [(self.row, self.col + offset) for offset in range(self.length)]
        return [(self.row + offset, self.col) for offset in range(self.length)]

    # ------------------------------------------------------------------ #
    # Movement
    # ------------------------------------------------------------------ #
    def shift(self, direction: int, steps: int) -> None:
        """
        Slide this vehicle `steps` cells along its orientation.

        direction = +1 means right (H) or down (V); -1 means left (H) or up (V).

        This only updates the vehicle's own coordinates. It does NOT check
        for collisions or board edges; Graph.is_valid_move does that before
        calling this.
        """
        delta = direction * steps
        if self.is_horizontal:
            self.col += delta
        else:
            self.row += delta

    def copy(self) -> "Vehicle":
        """
        Return an independent copy, so search branches don't share state.

        A shallow copy is enough because every field is an immutable int or
        str. copy.copy also keeps the subclass (a Car stays a Car).
        """
        return copy.copy(self)

    # ------------------------------------------------------------------ #
    # Display / comparison helpers
    # ------------------------------------------------------------------ #
    def __repr__(self) -> str:
        return (f"{type(self).__name__}({self.label!r}, row={self.row}, col={self.col}, "
                f"length={self.length}, orientation={self.orientation!r})")

    def __eq__(self, other) -> bool:
        if not isinstance(other, Vehicle):
            return NotImplemented
        return (self.label, self.row, self.col, self.length, self.orientation) == \
               (other.label, other.row, other.col, other.length, other.orientation)


class Car(Vehicle):
    """A vehicle of length 2. The target vehicle is always a Car."""

    def __init__(self, label: str, row: int, col: int, orientation: str):
        super().__init__(label, row, col, length=2, orientation=orientation)


class Truck(Vehicle):
    """A vehicle of length 3."""

    def __init__(self, label: str, row: int, col: int, orientation: str):
        super().__init__(label, row, col, length=3, orientation=orientation)
