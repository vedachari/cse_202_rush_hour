# cse_202_rush_hour

An algorithmic study of the **Rush Hour** sliding-block puzzle for CSE 202. The project models the puzzle as a search over board configurations, finds solutions with the fewest moves, and looks at how the starting layout of a board affects whether it can be solved and how hard it is.

You can play the puzzle by hand at <https://www.michaelfogleman.com/static/rush/>.

---

## Table of Contents

1. [The Puzzle](#the-puzzle)
2. [Research Questions](#research-questions)
3. [Problem Formulation](#problem-formulation)
   - [Input](#input)
   - [Output](#output)
   - [Objective Function](#objective-function)
4. [Approach](#approach)
   - [State-Space Model](#state-space-model)
   - [Search Algorithms](#search-algorithms)
   - [Rating a Board State (Heuristic)](#rating-a-board-state-heuristic)
5. [Difficulty Tiers](#difficulty-tiers)
6. [Limitations and Complexity](#limitations-and-complexity)
7. [Evaluation Plan](#evaluation-plan)
8. [Repository Contents](#repository-contents)
9. [TODO](#todo)
10. [References](#references)

---

## The Puzzle

Rush Hour is played on a $6 \times 6$ grid filled with vehicles. A designated **target vehicle** has to leave the board through an **exit** on its row. The other vehicles are in the way:

- **Cars** take up 2 consecutive cells; **trucks** take up 3.
- A vehicle can only slide along its orientation. Horizontal vehicles move left or right, and vertical vehicles move up or down.
- Vehicles cannot turn, pass through each other, overlap, or leave the board.
- Some boards also contain **walls**: fixed cells that never move and that no vehicle can enter or pass through.

The only way to clear a path is to move other vehicles out of the way. This is harder than it sounds. Freeing one vehicle can mean first moving vehicles that are nowhere near the target, and a move that helps now can block a move that will be needed later.

## Research Questions

The [project proposal](CSE202_%20Project%20Proposal.pdf) motivates these questions:

1. **Solvability:** Can the target vehicle escape from a given starting configuration? What makes a configuration impossible to solve?
2. **Optimality:** What is the smallest number of moves that solves a puzzle? How much more work does it take to find the *shortest* solution than to find *any* solution?
3. **Difficulty factors:** How do the number of vehicles, the board layout, and the chains of dependencies between blocking vehicles affect the number of moves needed?
4. **State-space size:** How many configurations can be reached from the start, and how does that number depend on the number of vehicles, the walls, and the layout?
5. **Difficulty estimation:** Can we predict how hard a puzzle is from its starting configuration alone (for example, by counting vehicles that block the target directly and indirectly, and checking whether those blockers have room to move)?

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

The same letters are used in solver output, so a move is written as, for example, `(B, +1, 3)`: vehicle `B` moves 3 cells in the $+1$ direction (down, since `B` is vertical). The michaelfogleman.com database writes boards as one 36-character string and uses `o` for empty cells, so the parser should also accept that form.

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
| Breadth-First Search (BFS) | Yes (all moves cost the same) | Baseline exact solver. Also counts every reachable state and decides solvability. |
| Depth-First Search (DFS) / greedy best-first | No | "Any solution" baseline, used to compare against the cost of finding an optimal solution. |
| A\* with heuristic $h(B)$ | Yes, if $h$ is admissible | Main solver. Should expand fewer states than BFS. |

A puzzle is **unsolvable** if and only if an exhaustive search (BFS) uses up every reachable state without reaching a goal. We will explore pruning edges of the state space graph that don't look promising.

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

Walls give a quick unsolvability check. If any wall lies in $R(v_r)$, the target can never reach the exit, so the puzzle can be rejected without searching. The same is true if a horizontal vehicle sits in $R(v_r)$, because it can never leave the exit row.

The formulation also describes factors that could make the heuristic more informative:

- **Blocker mobility:** a blocker with no legal moves is harder to clear than one that can move in several directions.
- **Indirect blockers:** vehicles that block the blockers, which are part of the dependency chain behind the target.
- **Branching factor:** states with more legal next moves give the search more options.
- **Move diversity:** prefer moving a new vehicle over moving the same vehicle again.

Any extension that will be used in A\* has to stay admissible, or the guarantee of an optimal solution is lost. Inadmissible versions can still be used in greedy search or as difficulty scores.

## Difficulty Tiers

Benchmark boards are split into three tiers:

| Tier | Vehicles | Walls | Idea |
|---|---|---|---|
| **Easy** | 4–6 | None | Small state space, short solutions. |
| **Medium** | 10–12 | None | More vehicles means more blockers and longer chains of dependencies. |
| **Hard** | 10–12 (same as Medium) | Yes, immovable | Same vehicle count as Medium, so any change in difficulty comes from the walls. |

All boards are $6 \times 6$, and the vehicle counts include the target car.

Keeping the Hard and Medium vehicle counts equal makes the comparison between them a controlled experiment on walls alone.

Walls can work in either direction. They block cells that vehicles would otherwise use to get out of the way, which can make solutions longer. They also remove positions from the state space, which can make the search *faster* even when the solution is longer. Measuring both effects is part of the evaluation. Walls in Hard boards must not lie in $R(v_r)$, or the puzzle is automatically unsolvable.

The tiers are defined by how the boards are built. Whether they really get harder in order is measured, not assumed (see [Evaluation Plan](#evaluation-plan)).

## Limitations and Complexity

- The number of reachable configurations is finite, but it grows quickly as more vehicles are added. In the worst case it is exponential in $k$.
- Generalized Rush Hour on an $n \times n$ board is known to be **PSPACE-complete** (Flake & Baum, 2002), so we should not expect a polynomial-time algorithm in general. This project fixes $n = 6$, which keeps every board's state space small enough for exact search (BFS and A\*), but that does not change the general hardness result.
- Whether a move is legal depends on the whole current configuration, not just one vehicle's position, so moves have to be generated again for every state.
- Memory is the bottleneck for BFS and A\*, because the visited set can become very large.

## Evaluation Plan

- **Correctness:** check every returned move sequence by replaying it on the board and confirming that each move is legal and the final state is a goal.
- **Optimality:** confirm that A\* finds solutions of the same length as BFS on every test puzzle.
- **Efficiency:** compare BFS, DFS/greedy, and A\* by states expanded, peak memory, and wall-clock time.
- **Difficulty analysis:** plot the optimal solution length against features of the starting configuration (number of vehicles, $C(B_0)$, depth of the blocker chain, blocker mobility) and see which features predict difficulty.
- **State-space analysis:** report the number of reachable states for each puzzle and how it grows with vehicle count and walls.
- **Tier comparison:** for Easy, Medium, and Hard boards, report the distribution of optimal solution lengths, states expanded, and runtime. Check that the tiers really get harder in order, and measure what walls do on their own by comparing Medium with Hard.

## Repository Contents

| File | Description |
|---|---|
| `CSE202_ Project Proposal.pdf` | Project motivation and research questions |
| `Rush_Hour_Formulation.pdf` | Formal problem definition, objective, and heuristic |
| `README.md` | This document |

*Source code, test puzzles, and results will be added as the project progresses.*

## TODO

### 1. Core implementation
- [ ] Choose the language and set up the project structure (source folder, tests, dependency file).
- [ ] Write the vehicle, wall, and board data structures, including the input-validation checks (in bounds, no overlap, contiguity, no vehicle on a wall, valid board).
- [ ] Write a parser that reads puzzle files into the board representation.
- [ ] Design a compact, hashable state encoding to use in the visited set.
- [ ] Write the move generator, which returns every legal $(v_k, d, s)$ from a state and treats walls as blocked cells.
- [ ] Write the goal test, $j_r = n - \ell_r$ (the target touches the right edge). Return the empty move list if $B_0$ is already a goal.
- [ ] Write the quick unsolvability check: reject the puzzle if any wall or horizontal vehicle lies in $R(v_r)$.
- [ ] Write a solution validator that replays a move list and checks every output constraint.
- [ ] Write a pretty-printer or visualizer for boards and solution sequences.

### 2. Search algorithms
- [ ] BFS: optimal solver, solvability checker, and reachable-state counter.
- [ ] DFS or greedy best-first: the "any solution" baseline.
- [ ] A\* with $h(B) = C(B) + 1$ for non-goal states and $0$ for goal states, using $C(B)$ as the tie-breaker as the secondary objective requires.
- [ ] Add counters to every solver for states expanded, peak frontier or visited size, and runtime.

### 3. Heuristic development
- [ ] Write up the admissibility proof for $h(B) = C(B) + 1$ (the sketch is in [Rating a Board State](#rating-a-board-state-heuristic)).
- [ ] Design improved heuristics that account for blocker mobility and indirect blockers (the blocker dependency chain), and check whether each one is admissible.
- [ ] Compare heuristics by how many states A\* expands.
- [ ] Define a **difficulty score** for a starting configuration and check how well it predicts the optimal solution length.

### 4. Test puzzles and testing
- [ ] Build the benchmark set for each tier (Easy, Medium, and Hard), either collected from the michaelfogleman.com database or generated. Every puzzle should be checked as solvable by BFS.
- [ ] Write a generator that takes a vehicle count and a wall count, places vehicles at random, and keeps only valid, solvable boards.
- [ ] Write unit tests for input validation, move generation, and the goal test.
- [ ] Write end-to-end tests that check solver output with the validator and compare it with known optimal move counts.

### 5. Experiments and analysis
- [ ] Run every solver on the benchmark set and record the metrics for each tier.
- [ ] Compare the tiers: check that Easy, Medium, and Hard really get harder in order, and measure what walls do on their own (Medium compared with Hard).
- [ ] Measure how the reachable state space grows with vehicle count and board size.
- [ ] Analyze which starting-board features correlate with difficulty.
- [ ] Make plots and tables for the report.

### 6. Write-up
- [ ] Write the final report: formulation, algorithms, correctness and optimality arguments, complexity analysis, experiments, and conclusions.
- [ ] Add usage instructions (how to install, run the solvers, and reproduce the experiments) to this README.

## References

- Project proposal: [CSE202_ Project Proposal.pdf](CSE202_%20Project%20Proposal.pdf)
- Problem formulation: [Rush_Hour_Formulation.pdf](Rush_Hour_Formulation.pdf)
- Play Rush Hour online and browse its puzzle database: <https://www.michaelfogleman.com/static/rush/>
- FlowingData, *Rush Hour puzzle solver and generator*: <https://flowingdata.com/2018/07/13/rush-hour-puzzle-solver-and-generator/>
- G. W. Flake and E. B. Baum, "Rush Hour is PSPACE-complete, or 'Why you should generously tip parking lot attendants'," *Theoretical Computer Science*, 270(1–2), 2002.
