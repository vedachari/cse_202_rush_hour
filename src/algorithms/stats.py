"""
Counters a search algorithm fills in while it runs.

  considered : boards generated: the start board plus every neighbor built
               from a move, including ones already seen before.
  visited    : boards taken off the queue/heap and expanded (their moves
               generated). Out-of-date A* heap entries that get skipped
               are not counted.
"""

from dataclasses import dataclass


@dataclass
class SearchStats:
    considered: int = 0
    visited: int = 0
