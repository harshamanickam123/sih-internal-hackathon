"""
A* Pathfinding for warehouse robot navigation.

Finds a shortest traversable path on a 2D warehouse grid while
avoiding blocked cells.
"""

import heapq
from typing import Dict, List, Optional, Set, Tuple

GridPoint = Tuple[int, int]


class AStarPathfinder:
    """Grid-based A* pathfinder for warehouse robots."""

    def __init__(self, width: int, height: int,
                 obstacles: Optional[Set[GridPoint]] = None):
        self.width = width
        self.height = height
        self.obstacles = obstacles or set()

    def is_valid(self, point: GridPoint) -> bool:
        x, y = point
        return (
            0 <= x < self.width
            and 0 <= y < self.height
            and point not in self.obstacles
        )

    @staticmethod
    def heuristic(a: GridPoint, b: GridPoint) -> int:
        """Manhattan distance heuristic."""
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    def neighbors(self, point: GridPoint) -> List[GridPoint]:
        x, y = point

        candidates = [
            (x + 1, y),
            (x - 1, y),
            (x, y + 1),
            (x, y - 1),
        ]

        return [p for p in candidates if self.is_valid(p)]

    def find_path(
        self,
        start: GridPoint,
        goal: GridPoint,
    ) -> Optional[List[GridPoint]]:
        """
        Find a shortest path from start to goal.

        Returns:
            List of grid points from start to goal, or None if
            no valid path exists.
        """

        if not self.is_valid(start) or not self.is_valid(goal):
            return None

        if start == goal:
            return [start]

        open_set = []
        heapq.heappush(open_set, (0, start))

        came_from: Dict[GridPoint, GridPoint] = {}
        g_score: Dict[GridPoint, int] = {start: 0}

        while open_set:
            _, current = heapq.heappop(open_set)

            if current == goal:
                return self._reconstruct_path(came_from, current)

            for neighbor in self.neighbors(current):
                tentative_g = g_score[current] + 1

                if tentative_g < g_score.get(neighbor, float("inf")):
                    came_from[neighbor] = current
                    g_score[neighbor] = tentative_g

                    f_score = tentative_g + self.heuristic(
                        neighbor,
                        goal,
                    )

                    heapq.heappush(
                        open_set,
                        (f_score, neighbor),
                    )

        return None

    @staticmethod
    def _reconstruct_path(
        came_from: Dict[GridPoint, GridPoint],
        current: GridPoint,
    ) -> List[GridPoint]:
        path = [current]

        while current in came_from:
            current = came_from[current]
            path.append(current)

        path.reverse()
        return path
