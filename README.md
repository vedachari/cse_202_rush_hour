# cse_202_rush_hour

An algorithmic study of the **Rush Hour** sliding-block puzzle for CSE 202. The project models the puzzle as a search over board configurations and finds **optimal** (fewest-move) solutions with BFS and with A\* using three different heuristics. The solvers are tested on 1,000 puzzles from Michael Fogleman's Rush Hour database and on randomly generated puzzles.

You can play the puzzle by hand at <https://www.michaelfogleman.com/static/rush/>.

---

## Table of Contents

1. [The Puzzle](#the-puzzle)
2. [Questions](#questions)
3. [Problem Formulation](#problem-formulation)
   - [Input](#input)
   - [Output](#output)
   - [Objective Function](#objective-function)
4. [Approach](#approach)
   - [State-Space Model](#state-space-model)
   - [Search Algorithms](#search-algorithms)
   - [Heuristics](#heuristics)
5. [Benchmark Data](#benchmark-data)
6. [Limitations and Complexity](#limitations-and-complexity)
7. [Evaluation Plan](#evaluation-plan)
8. [Running the Code](#running-the-code)
9. [Repository Contents](#repository-contents)
10. [TODO](#todo)
11. [References](#references)

---

## The Puzzle

Rush Hour is played on a $6 \times 6$ grid filled with vehicles. A designated **target vehicle** has to leave the board through an **exit** on its row. The other vehicles are in the way:

- **Cars** take up 2 consecutive cells; **trucks** take up 3.
- A vehicle can only slide along its orientation. Horizontal vehicles move left or right, and vertical vehicles move up or down.
- Vehicles cannot turn, pass through each other, overlap, or leave the board.
- Some boards also contain **walls**: fixed cells that never move and that no vehicle can enter or pass through.

The only way to clear a path is to move other vehicles out of the way. This is harder than it sounds. Freeing one vehicle can mean first moving vehicles that are nowhere near the target, and a move that helps now can block a move that will be needed later.

## Questions

Every puzzle used is solvable, so the project focuses on finding the shortest solution efficiently:

1. **Optimal solutions:** Do BFS and A\* find an optimal solution for every puzzle, matching the listed move count?
2. **Efficiency:** How many fewer boards does A\* explore than BFS, and how does that depend on the strength of the heuristic?

## Problem Formulation

The full formulation is in [Rush_Hour_Formulation.pdf](Rush_Hour_Formulation.pdf). It is summarized below.

### Input

The input is a $6 \times 6$ board $B_0$ (so $n = 6$ throughout) with $k = c + t$ vehicles ($c$ cars and $t$ trucks). Each vehicle is a tuple

$$v_k = (p_k, \ell_k, o_k)$$

where:

- $p_k = (i_k, j_k)$ is the vehicle's starting position: the leftmost cell of a horizontal vehicle or the topmost cell of a vertical one. Coordinates are 0-indexed $(row, col)$ with $(0, 0)$ at the top-left corner,
- $\ell_k \in \{2, 3\}$ is its length (car or truck),
- $o_k \in \{H, V\}$ is its orientation (horizontal or vertical).

The board can also contain a set of **walls** $W \subseteq \{0, \dots, n-1\}^2$. These are cells that are permanently blocked. Walls never move, so they are part of the puzzle instance and not part of the changing state. Boards without walls have $W = \emptyset$.

The board also has a designated **target vehicle** $v_r$ and an **exit**.

**Convention:** the target vehicle is always horizontal ($o_r = H$), and the exit is always at the **right edge** of the target's row (just past column $n-1$). This does not lose any generality. A puzzle with a vertical target and its exit in that column is the same puzzle with the whole board rotated by $90^\circ$: rotating swaps every vehicle's orientation but keeps every adjacency and blocking relationship. Any vertical-target instance can therefore be rotated into this form, solved, and its moves mapped back. In the same way, an exit on the left edge is the same puzzle with the board mirrored left-to-right.

The target is always a **car** ($\ell_r = 2$). In every puzzle used here it is in **row 2** ($i_r = 2$), so the exit is at the right end of row 2, as in the physical game. (The code itself accepts the target in any row and puts the exit at the right end of whichever row it is in.)

All the other vehicles can be horizontal or vertical. Every vehicle, including the target, moves only along its own orientation.

The cells occupied by vehicle $v_k$ are

$$
P_k =
\begin{cases}
\{(i_k, j_k), (i_k, j_k+1), \dots, (i_k, j_k+\ell_k-1)\} & o_k = H \\
\{(i_k, j_k), (i_k+1, j_k), \dots, (i_k+\ell_k-1, j_k)\} & o_k = V
\end{cases}
$$

**Input constraints:**

- **In bounds:** every vehicle lies entirely on the board:
  - $0 \le i_k < n,\ 0 \le j_k \le n - \ell_k$ if $o_k = H$
  - $0 \le i_k \le n - \ell_k,\ 0 \le j_k < n$ if $o_k = V$
- **No overlap:** $P_a \cap P_b = \emptyset$ for all $a \ne b$.
- **No walls under vehicles:** $P_k \cap W = \emptyset$ for every vehicle $v_k$.
- **Contiguity:** every vehicle occupies exactly $\ell_k$ consecutive cells along its orientation.
- **Valid board:** every occupied cell belongs to exactly one vehicle or is a wall.

**Puzzle file format:** a board is written as 6 lines of 6 characters each, listing rows 0 to 5 from top to bottom:

- `A` is the target car, which must be horizontal and length 2.
- `B`, `C`, `D`, ... are the other vehicles (any uppercase letter except `X`, which is reserved because `x` marks walls). Each letter fills exactly the cells its vehicle covers, and the vehicle's length and orientation are worked out from those cells.
- `.` is an empty cell.
- `x` is a wall.

Example (5 vehicles and one wall; solvable in 3 moves: `(B, +1, 3)`, `(C, -1, 1)`, `(A, +1, 4)`):

```
..B...
..B.C.
AAB.C.
...DD.
x....E
.....E
```

The same letters are used in solver output, so a move is written as, for example, `(B, +1, 3)`: vehicle `B` moves 3 cells in the $+1$ direction (down, since `B` is vertical). The parser also accepts the database's one-line, 36-character form, which uses `o` for empty cells (see [Benchmark Data](#benchmark-data)).

### Output

The output is an ordered list of moves $M = (m_1, m_2, \dots, m_q)$ that turns $B_0$ into a solved configuration. Each move is a tuple

$$m_i = (v_k, d, s)$$

where:

- $v_k$ is the vehicle being moved,
- $d \in \{-1, +1\}$ is the direction along the vehicle's orientation,
- $s \in \mathbb{Z}_{>0}$ is the number of cells moved. A single move can slide a vehicle several cells as long as every cell along the way is empty (no vehicle and no wall) and on the board.

**Output constraints:**

- Each move involves exactly one vehicle.
- A vehicle cannot move through or onto another vehicle or a wall.
- A vehicle cannot move off the board.
- The board must remain valid after every move.
- **The last move is the target driving to the exit.** $m_q$ moves $v_r$ right ($d = +1$) until it touches the right edge, so in $B_q$ the target sits at $j_r = n - \ell_r = 4$. That move is counted in $|M|$.

A configuration is a **goal** exactly when the target touches the right edge ($j_r = n - \ell_r = 4$, so with the target in row 2 it covers cells $(2, 4)$ and $(2, 5)$). If $B_0$ is already a goal, the answer is the empty move list ($q = 0$).

The moves produce a sequence of valid configurations:

$$B_0 \xrightarrow{m_1} B_1 \xrightarrow{m_2} \cdots \xrightarrow{m_q} B_q$$

### Objective Function

**Primary objective:** minimize the total number of moves.

$$\min |M| = \min q$$

Since the target's drive to the exit is a move, every unsolved puzzle needs $q \ge 1$.

**Blockers.** Let $R(v_r)$ be the set of cells between the target vehicle and the exit, $R(v_r) = \{(i_r, j) : j_r + \ell_r \le j \le n-1\}$. The number of vehicles directly blocking the target is

$$C(B) = \left|\{ v_k : P_k \cap R(v_r) \ne \emptyset \}\right|$$

$C(B)$ is not a second objective: solutions are compared only by move count. It is used by the A\* heuristics (see [Heuristics](#heuristics)).

## Approach

### State-Space Model

- **State:** a board configuration, meaning the positions of all vehicles. Each vehicle's length and orientation never change, so a state only needs to store each vehicle's position along its axis of movement.
- **Start state:** $B_0$.
- **Goal test:** the target touches the right edge ($j_r = n - \ell_r$). Once $C(B) = 0$, a single target move reaches a goal.
- **Transitions:** every legal move $(v_k, d, s)$ from the current state. Each transition costs 1, whatever the value of $s$.
- **Visited set:** both searches remember the boards they have reached, which prevents loops. BFS never adds a board twice. A\* only adds a board again if it finds a shorter path to it.

### Search Algorithms

| Algorithm | Finds optimal solution? | Role in the project |
|---|---|---|
| Breadth-First Search (BFS) | Yes (all moves cost the same) | Baseline. Its move count should match the database's optimal count. |
| A\* with heuristic $h(B)$ | Yes, if $h$ is admissible | Should find optimal solutions while exploring fewer boards than BFS. |

A\* expands boards in order of $f(B) = g(B) + h(B)$, where $g(B)$ is the number of moves taken to reach $B$. Boards with the same $f$ are ordered by a tie-breaker that prefers boards whose blockers have more legal moves, then boards with more legal moves overall. The tie-breaker only changes the order among equal-$f$ boards, so it does not affect optimality.

### Heuristics

A\* is run with three heuristics, from weakest to strongest. All three are $0$ on a goal board and never overestimate the moves left (they are **admissible**), so A\* still finds optimal solutions with each of them.

| Name | $h(B)$ for a non-goal board | Why it never overestimates |
|---|---|---|
| `h_blockers` | $1 + C(B)$ | Each blocker has to move at least once, and then the target needs one more move to reach the exit. |
| `h_stuck` | `h_blockers` $+ 1$ if some blocker can't leave the target's row in one slide | A vehicle outside the target's row has to move first. This is added once, because one vehicle may be in the way of several blockers. |
| `h_chain` | `h_blockers` + the most vehicles in the way of any one blocker (using that blocker's easier direction) | Each of those vehicles has to move at least once. It takes the max over blockers, not the sum, because blockers can share the vehicles in their way. |

On every solvable board, `h_blockers` $\le$ `h_stuck` $\le$ `h_chain`. A stronger heuristic should let A\* expand fewer boards.

## Benchmark Data

All puzzle files are in [`databases/`](databases/) and use the same one-line-per-puzzle format:

```
60 IBBxooIooLDDJAALooJoKEEMFFKooMGGHHHM 2332
```

| Field | Example | Meaning |
|---|---|---|
| Moves | `60` | Length of the optimal solution. |
| Board | `IBBxooIoo...` | The unsolved board as one 36-character string, in row-major order. `o` is an empty cell, `x` is a wall, `A` is the target, and the other uppercase letters are the other vehicles. |
| Cluster size | `2332` | The number of distinct boards reachable from this one. |

Note that `O` (uppercase) is a vehicle, while `o` (lowercase) is an empty cell.

**`rush1000.txt`** holds 1,000 puzzles from Michael Fogleman's Rush Hour database (<https://www.michaelfogleman.com/rush/>). These are some of the hardest puzzles in the database (38–60 optimal moves), sorted from most to fewest moves, so puzzle 1 is the hardest. They have 9–14 vehicles and 0–2 walls.

**`no_walls.txt`, `one_walls.txt`, `two_walls.txt`** hold 20 random puzzles each, made with the puzzle generator. Each board has 12 vehicles (including the target; each other vehicle has a 25% chance of being a truck) and 0, 1, or 2 walls. Every board is solved with BFS when it is generated, so every one is solvable and its listed move count is optimal. Random boards are usually much easier than the database puzzles.

## Limitations and Complexity

- The number of reachable configurations is finite, but it grows quickly as more vehicles are added. In the worst case it is exponential in $k$.
- Generalized Rush Hour on an $n \times n$ board is known to be **PSPACE-complete** (Flake & Baum, 2002), so we should not expect a polynomial-time algorithm in general. This project fixes $n = 6$, which keeps every board's state space small enough for exact search (BFS and A\*), but that does not change the general hardness result.
- Whether a move is legal depends on the whole current configuration, not just one vehicle's position, so moves have to be generated again for every state.
- Memory is the bottleneck for BFS and A\*, because the visited set can become very large.

## Evaluation Plan

Each algorithm (BFS, and A\* with each heuristic) is run on the puzzle files in `databases/`. For each puzzle we record:

- **Moves:** the number of moves in the solution, compared with the listed optimal count. Every algorithm should match it.
- **Correctness:** every solution is replayed with `validate_solution` to confirm that each move is legal, the board isn't solved before the last move, and the final board is solved.
- **Boards considered:** every board the search generates, including repeats.
- **Boards visited:** every board the search expands.
- **Time** taken.

The main comparison is how many fewer boards A\* considers and visits than BFS, and how that changes with the strength of the heuristic.

## Running the Code

**Requirements:** Python 3.10 or newer. Only the standard library is used. Run everything from the **repo root**.

### Experiments

```bash
python experiments.py                                      # BFS on all of rush1000.txt
python experiments.py --algorithms all --puzzles 1-50      # BFS and all three A* versions on puzzles 1-50
python experiments.py --database databases/two_walls.txt --algorithms all
```

To save the output, redirect it into `experiment_results/`:

```bash
python experiments.py --algorithms all > experiment_results/rush_1000_output.txt
```

| Option | Default | Meaning |
|---|---|---|
| `--algorithms` | `bfs` | `bfs`, `astar_blockers`, `astar_stuck`, `astar_chain`, or `all`. Give several to compare them. |
| `--puzzles` | `all` | Which puzzles to run, by line number: `all`, `7`, `1-10`, or a mix such as `1,5,20-25`. |
| `--database` | `databases/rush1000.txt` | Which puzzle file to use. |
| `--quiet` | off | Print only the summary, not a line per puzzle. |
| `--top` | `10` | How many of the hardest boards to show in the summary. |
| `--show` | `2` | How many mismatched boards to print. |
| `--mismatch-file` | `experiment_results/mismatches.txt` | Where to save every board whose solution doesn't match the optimal count. |

The output has one line per puzzle (moves found, optimal moves, time, boards considered and visited, and `ok` or what went wrong), then a summary for each algorithm, a comparison table when more than one algorithm runs, and any mismatches.

### Puzzle generator

```bash
python src/puzzle_generator/puzzle_generator.py --walls two --count 20 --out databases/two_walls.txt
```

| Option | Default | Meaning |
|---|---|---|
| `--walls` | `no` | Walls per board: `no`, `one`, or `two`. |
| `--count` | `1` | How many puzzles to make. |
| `--seed` | random | Random seed, for repeatable output. |
| `--out` | print to screen | File to write. |

## Repository Contents

| Path | Description |
|---|---|
| `CSE202_ Project Proposal.pdf` | Project motivation and research questions |
| `Rush_Hour_Formulation.pdf` | Formal problem definition, objective, and heuristic |
| `databases/` | Puzzle files (see [Benchmark Data](#benchmark-data)) |
| `experiment_results/` | Saved output from `experiments.py` |
| `experiments.py` | Runs the solvers on a puzzle file and prints a summary |
| `src/state_space/` | Vehicles (`vehicle.py`), board representation (`graph_implementation.py`), parser, solution validator, and heuristics (`heuristic.py`) |
| `src/algorithms/` | BFS, A\*, and the board counters (`stats.py`) |
| `src/puzzle_generator/` | Random puzzle generator |

## References

- Project proposal: [CSE202_ Project Proposal.pdf](CSE202_%20Project%20Proposal.pdf)
- Problem formulation: [Rush_Hour_Formulation.pdf](Rush_Hour_Formulation.pdf)
- Michael Fogleman, Rush Hour database: <https://www.michaelfogleman.com/rush/>
- Play Rush Hour online: <https://www.michaelfogleman.com/static/rush/>
- G. W. Flake and E. B. Baum, "Rush Hour is PSPACE-complete, or 'Why you should generously tip parking lot attendants'," *Theoretical Computer Science*, 270(1–2), 2002.
