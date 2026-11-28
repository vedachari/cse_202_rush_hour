# cse_202_rush_hour

An algorithmic study of the **Rush Hour** sliding-block puzzle for CSE 202. The project models the puzzle as a search over board configurations and uses graph search to find **optimal** (fewest-move) solutions. The solvers are tested on 1,000 puzzles from Michael Fogleman's Rush Hour database, which lists the optimal move count for each one.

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
   - [Rating a Board State (Heuristic)](#rating-a-board-state-heuristic)
5. [Benchmark Data](#benchmark-data)
6. [Limitations and Complexity](#limitations-and-complexity)
7. [Evaluation Plan](#evaluation-plan)
8. [Running the Experiments](#running-the-experiments)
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

Every puzzle in the benchmark set is solvable, so the project focuses on finding the shortest solution:

1. **Optimal solutions:** Can a graph search algorithm find an optimal solution for each of the 1,000 puzzles, matching the move count listed in the database?
2. **Comparison:** How many moves do the solutions from the different search algorithms take, compared with the optimal count?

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

The target is always a **car** ($\ell_r = 2$) in **row 2** ($i_r = 2$), so the exit is at the right end of row 2, as in the physical game.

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

- `A` is the target car, which must be horizontal, length 2, in row 2.
- `B`, `C`, `D`, ... are the other vehicles. Each letter fills exactly the cells its vehicle covers, and the vehicle's length and orientation are worked out from those cells.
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

A configuration is a **goal** exactly when the target touches the right edge ($j_r = n - \ell_r = 4$, so it covers cells $(2, 4)$ and $(2, 5)$). If $B_0$ is already a goal, the answer is the empty move list ($q = 0$).

The moves produce a sequence of valid configurations:

$$B_0 \xrightarrow{m_1} B_1 \xrightarrow{m_2} \cdots \xrightarrow{m_q} B_q$$

### Objective Function

**Primary objective:** minimize the total number of moves.

$$\min |M| = \min q$$

Since the target's drive to the exit is a move, every unsolved puzzle needs $q \ge 1$.

**Secondary objective (tie-breaker):** prefer configurations with fewer vehicles directly blocking the target. Let $R(v_r)$ be the set of cells between the target vehicle and the exit, $R(v_r) = \{(i_r, j) : j_r + \ell_r \le j \le n-1\}$. Then

$$C(B) = \left|\{ v_k : P_k \cap R(v_r) \ne \emptyset \}\right|$$

Solutions are compared by move count first. Fewer blockers is used only to choose between configurations that are otherwise equivalent.

## Approach

### State-Space Model

- **State:** a board configuration, meaning the positions of all vehicles. Each vehicle's length and orientation never change, so a state only needs to store each vehicle's position along its axis of movement.
- **Start state:** $B_0$.
- **Goal test:** the target touches the right edge ($j_r = n - \ell_r$). Once $C(B) = 0$, a single target move reaches a goal.
- **Transitions:** every legal move $(v_k, d, s)$ from the current state. Each transition costs 1, whatever the value of $s$.
- **Visited set:** states that have already been explored are not explored again, which prevents loops.

### Search Algorithms

| Algorithm | Finds optimal solution? | Role in the project |
|---|---|---|
| Breadth-First Search (BFS) | Yes (all moves cost the same) | Baseline. Its move count should match the database's optimal count. |
| Depth-First Search (DFS) / greedy best-first | No | Finds *a* solution, which can be much longer than optimal. |
| A\* with heuristic $h(B)$ | Yes, if $h$ is admissible | Should find optimal solutions while exploring fewer boards than BFS. |

We will also explore pruning edges of the state-space graph that don't look promising.

### Rating a Board State (Heuristic)

The base heuristic counts the vehicles directly blocking the target, plus the target's own final move:

$$
h(B) =
\begin{cases}
0 & \text{if } B \text{ is a goal } (j_r = n - \ell_r) \\
C(B) + 1 & \text{otherwise}
\end{cases}
$$

A lower score is better. Before the target can drive out, each direct blocker has to be moved at least once, and those are different moves because each move involves only one vehicle. Then the target needs one more move to reach the exit. So $h(B)$ never overestimates the remaining moves, which makes it **admissible**: A\* with this heuristic still returns optimal solutions. (The formulation PDF uses $h(B) = C(B)$. That is also admissible, but the $+1$ makes it more accurate now that the final move is counted.)

The formulation also describes factors that could make the heuristic more informative:

- **Blocker mobility:** a blocker with no legal moves is harder to clear than one that can move in several directions.
- **Indirect blockers:** vehicles that block the blockers, which are part of the dependency chain behind the target.
- **Branching factor:** states with more legal next moves give the search more options.
- **Move diversity:** prefer moving a new vehicle over moving the same vehicle again.

Any extension that will be used in A\* has to stay admissible, or the guarantee of an optimal solution is lost. Inadmissible versions can still be used in greedy search.

## Benchmark Data

The benchmark boards come from Michael Fogleman's Rush Hour database (<https://www.michaelfogleman.com/rush/>). [`rush1000.txt`](rush1000.txt) holds 1,000 of its puzzles, all on a $6 \times 6$ grid and all solvable. Each line describes one puzzle:

```
60 IBBxooIooLDDJAALooJoKEEMFFKooMGGHHHM 2332
```

| Field | Example | Meaning |
|---|---|---|
| Moves | `60` | Length of the optimal solution, as listed by the database. |
| Board | `IBBxooIoo...` | The unsolved board as one 36-character string, in row-major order (row 0 left to right, then row 1, and so on). `o` is an empty cell, `x` is a wall, `A` is the target (the red car), and `B`–`Z` are the other vehicles. |
| Cluster size | `2332` | The number of distinct boards reachable from this one. |

The file is sorted from most to fewest moves. Every board parses with `parse_board`, and the target is always in row 2. Note that `O` (uppercase) is a vehicle, while `o` (lowercase) is an empty cell.

| | Range | Breakdown |
|---|---|---|
| Optimal moves | 38–60 | Mean about 41 |
| Vehicles (including the target) | 9–14 | 9: 7, 10: 82, 11: 259, 12: 399, 13: 227, 14: 26 |
| Walls | 0–2 | 0: 225, 1: 385, 2: 390 |

These are some of the hardest puzzles in the database, which makes them a good stress test for the solvers. The listed optimal move count gives a reference for every puzzle: BFS should match it exactly, and the other algorithms can be measured against it. Matching it also confirms that the database counts the target's final drive to the exit as a move, as our formulation does.

## Limitations and Complexity

- The number of reachable configurations is finite, but it grows quickly as more vehicles are added. In the worst case it is exponential in $k$.
- Generalized Rush Hour on an $n \times n$ board is known to be **PSPACE-complete** (Flake & Baum, 2002), so we should not expect a polynomial-time algorithm in general. This project fixes $n = 6$, which keeps every board's state space small enough for exact search (BFS and A\*), but that does not change the general hardness result.
- Whether a move is legal depends on the whole current configuration, not just one vehicle's position, so moves have to be generated again for every state.
- Memory is the bottleneck for BFS and A\*, because the visited set can become very large.

## Evaluation Plan

Every algorithm is run on all 1,000 puzzles in `rush1000.txt`. For each puzzle we record:

- **Solved:** whether the algorithm found a solution.
- **Moves:** the number of moves in the solution, compared with the database's optimal count. An optimal algorithm (BFS or A\*) should match it on every puzzle.
- **Correctness:** every solution is replayed with `validate_solution` to confirm that each move is legal and the final board is solved.

Results are summarized per algorithm: the number of puzzles solved, and how many of those solutions are optimal.

## Running the Experiments

**Requirements:** Python 3.10 or newer. Only the standard library is used, so there is nothing to install.

Run everything from the **repo root**, because the code imports its modules as `src.state_space...` and `src.algorithms...`:

```bash
python experiments.py                            # BFS on all 1,000 puzzles
python experiments.py --puzzles 1-10             # puzzles 1 to 10
python experiments.py --puzzles 1,5,20-25        # single puzzles and ranges
python experiments.py --top 20 --quiet           # summary only, show the 20 hardest boards
```

Puzzles are numbered by their line in `rush1000.txt`, starting at 1. The file is sorted from most to fewest moves, so puzzle 1 is the hardest.

| Option | Default | Meaning |
|---|---|---|
| `--algorithms` | `bfs` | Which solvers to run. Give several (for example `--algorithms bfs astar`) to compare them. |
| `--puzzles` | `all` | Which puzzles to run: `all`, a single number, a range such as `1-10`, or a comma-separated mix such as `1,5,20-25`. |
| `--top` | `10` | How many of the hardest boards to show in the summary. |
| `--database` | `rush1000.txt` | Path to a different database file in the same format. |
| `--quiet` | off | Print only the summary, not a line per puzzle. |

**Output.** Unless `--quiet` is set, each puzzle gets one line with the number of moves found, the database's optimal count, the time taken, and a status: `ok`, `DIFFERS by +N`, `INVALID`, or `NO SOLUTION`. Every solution is checked with `validate_solution` before it is counted.

At the end, the summary for each algorithm shows:

- how many puzzles were run, solved, optimal, different from the database's count, and failed, plus the total and average time;
- every board whose move count differs from the database's count, with the difference and the board string;
- every board with no valid solution, and why;
- the hardest boards (the longest solutions found), each drawn as a grid with its vehicle and wall counts;
- the slowest board.

When more than one algorithm runs, a comparison table at the end lists each algorithm's solved count, optimal count, average moves, and total time.

## Repository Contents

| File | Description |
|---|---|
| `CSE202_ Project Proposal.pdf` | Project motivation and research questions |
| `Rush_Hour_Formulation.pdf` | Formal problem definition, objective, and heuristic |
| `rush1000.txt` | 1,000 benchmark puzzles from Michael Fogleman's database (see [Benchmark Data](#benchmark-data)) |
| `experiments.py` | Runs the solvers on the database and prints a summary (see [Running the Experiments](#running-the-experiments)) |
| `src/state_space/` | Board representation, parser, and solution validator |
| `src/algorithms/` | Search algorithms |
| `README.md` | This document |

## TODO

### 1. Core implementation
- [x] Choose the language and set up the project structure: Python, with `src/state_space/` and `src/algorithms/`.
- [x] Write the vehicle, wall, and board data structures, including the input-validation checks (in bounds, no overlap, contiguity, no vehicle on a wall, valid board).
- [x] Write a parser that reads puzzle files into the board representation.
- [x] Design a compact, hashable state encoding to use in the visited set (`Graph.state_key`).
- [x] Write the move generator, which returns every legal $(v_k, d, s)$ from a state and treats walls as blocked cells (`Graph.get_valid_moves`).
- [x] Write the goal test (`Graph.is_solved`).
- [x] Write a solution validator that replays a move list and checks every output constraint (`validate_solution`).
- [x] Write a loader for `rush1000.txt` that returns each puzzle's board and its optimal move count (`load_database` in `parser.py`).

### 2. Search algorithms
- [x] BFS.
- [ ] DFS or greedy best-first.
- [ ] A\* with $h(B) = C(B) + 1$ for non-goal states and $0$ for goal states, using $C(B)$ as the tie-breaker as the secondary objective requires.

### 3. Heuristic development
- [ ] Write up the admissibility proof for $h(B) = C(B) + 1$ (the sketch is in [Rating a Board State](#rating-a-board-state-heuristic)).
- [ ] Design improved heuristics that account for blocker mobility and indirect blockers (the blocker dependency chain), and check whether each one is admissible.

### 4. Testing
- [ ] Check BFS against `rush1000.txt`: its move count should equal the database's optimal count for every puzzle.
- [ ] Write unit tests for input validation, move generation, and the goal test.
- [ ] Write end-to-end tests that check solver output with the validator.

### 5. Experiments and analysis
- [ ] Run every algorithm on all 1,000 puzzles and record whether it solved each one and how many moves the solution took.
- [ ] Compare each algorithm's move counts with the database's optimal counts.
- [ ] Make plots and tables for the report.

### 6. Write-up
- [ ] Write the final report: formulation, algorithms, correctness and optimality arguments, complexity analysis, experiments, and conclusions.
- [x] Add usage instructions (how to install, run the solvers, and reproduce the experiments) to this README.

## References

- Project proposal: [CSE202_ Project Proposal.pdf](CSE202_%20Project%20Proposal.pdf)
- Problem formulation: [Rush_Hour_Formulation.pdf](Rush_Hour_Formulation.pdf)
- Michael Fogleman, Rush Hour database: <https://www.michaelfogleman.com/rush/>
- Play Rush Hour online: <https://www.michaelfogleman.com/static/rush/>
- FlowingData, *Rush Hour puzzle solver and generator*: <https://flowingdata.com/2018/07/13/rush-hour-puzzle-solver-and-generator/>
- G. W. Flake and E. B. Baum, "Rush Hour is PSPACE-complete, or 'Why you should generously tip parking lot attendants'," *Theoretical Computer Science*, 270(1–2), 2002.
