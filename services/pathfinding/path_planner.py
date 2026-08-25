"""
Warehouse path-planning helper built on top of A*.

Provides a simple interface for converting warehouse coordinates
into a collision-free sequence of grid waypoints.
"""

from typing import Iterable, List, Optional, Set, Tuple

from .a_star import AStarPathfinder

GridPoint = Tuple[int, int]


class WarehousePathPlanner:
    """High-level path planner for warehouse robots."""

    def __init__(
        self,
        width: int,
        height: int,
        obstacles: Optional[Iterable[GridPoint]] = None,
    ):
        obstacle_set: Set[GridPoint] = set(obstacles or [])

        self.pathfinder = AStarPathfinder(
            width=width,
            height=height,
            obstacles=obstacle_set,
        )

    def plan(
        self,
        start: GridPoint,
        goal: GridPoint,
    ) -> Optional[List[GridPoint]]:
        """Return an A* route between two warehouse positions."""
        return self.pathfinder.find_path(start, goal)

    @staticmethod
    def simplify_path(path: List[GridPoint]) -> List[GridPoint]:
        """
        Remove intermediate points when the robot continues
        in the same direction.
        """

        if len(path) <= 2:
            return path

        simplified = [path[0]]

        previous_direction = (
            path[1][0] - path[0][0],
            path[1][1] - path[0][1],
        )

        for index in range(2, len(path)):
            current_direction = (
                path[index][0] - path[index - 1][0],
                path[index][1] - path[index - 1][1],
            )

            if current_direction != previous_direction:
                simplified.append(path[index - 1])

            previous_direction = current_direction

        simplified.append(path[-1])

        return simplified
