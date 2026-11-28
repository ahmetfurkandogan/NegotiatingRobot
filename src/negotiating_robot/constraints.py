"""Candidate generation and hard safety validation for one planner step."""

from dataclasses import dataclass
from math import isfinite
from types import MappingProxyType

from .domain import Action, LoadState, ObstacleKind, Position, TaskState, WorldState


OUT_OF_BOUNDS = "OUT_OF_BOUNDS"
BLOCKED_CELL = "BLOCKED_CELL"
COLLISION = "COLLISION"
INSUFFICIENT_ENERGY = "INSUFFICIENT_ENERGY"
INVALID_TASK_TRANSITION = "INVALID_TASK_TRANSITION"
SAFE = "SAFE"

_MOVEMENT_ACTIONS = frozenset(
    {
        Action.MOVE_NORTH,
        Action.MOVE_SOUTH,
        Action.MOVE_WEST,
        Action.MOVE_EAST,
    }
)
ACTION_ENERGY_COSTS = MappingProxyType({
    Action.MOVE_NORTH: 0.5,
    Action.MOVE_SOUTH: 1.1,
    Action.MOVE_WEST: 1.0,
    Action.MOVE_EAST: 1.5,
    Action.WAIT: 0.0,
    Action.PICKUP: 0.5,
    Action.DELIVER: 0.5,
})


@dataclass(frozen=True, slots=True)
class HardConstraintResult:
    """The result of the safety gate, without any soft objective score."""

    safe: bool
    reason_code: str

    @property
    def is_safe(self) -> bool:
        """Compatibility alias for callers that phrase the result as a predicate."""
        return self.safe


def generate_candidates(state: WorldState) -> tuple[Action, ...]:
    """Return every bounded action in the stable :class:`Action` enum order.

    Feasibility is deliberately left to ``validate_action`` so candidate
    generation does not duplicate or weaken the safety gate.
    """
    del state
    return tuple(Action)


def validate_action(state: WorldState, action: Action) -> HardConstraintResult:
    """Validate hard constraints for one action; never compute an objective score."""
    if any(obstacle.position == state.robot.position for obstacle in state.obstacles):
        return HardConstraintResult(False, COLLISION)

    if not isfinite(state.robot.battery) or not isfinite(state.battery_reserve):
        return HardConstraintResult(False, INSUFFICIENT_ENERGY)

    if action in _MOVEMENT_ACTIONS:
        target = state.robot.position.move(action)
        if not _in_bounds(state, target):
            return HardConstraintResult(False, OUT_OF_BOUNDS)

        target_obstacles = tuple(
            obstacle for obstacle in state.obstacles if obstacle.position == target
        )
        if any(obstacle.kind is ObstacleKind.STATIC for obstacle in target_obstacles):
            return HardConstraintResult(False, BLOCKED_CELL)
        if any(obstacle.kind is ObstacleKind.DYNAMIC for obstacle in target_obstacles):
            return HardConstraintResult(False, COLLISION)

    if state.robot.battery - ACTION_ENERGY_COSTS[action] < state.battery_reserve:
        return HardConstraintResult(False, INSUFFICIENT_ENERGY)

    if action is Action.PICKUP:
        if (
            state.task.state is not TaskState.PENDING
            or state.robot.position != state.task.pickup
            or state.robot.load is not LoadState.EMPTY
        ):
            return HardConstraintResult(False, INVALID_TASK_TRANSITION)
    elif action is Action.DELIVER:
        if (
            state.task.state is not TaskState.PICKED_UP
            or state.robot.position != state.task.delivery
            or state.robot.load is not LoadState.LOADED
        ):
            return HardConstraintResult(False, INVALID_TASK_TRANSITION)

    return HardConstraintResult(True, SAFE)


def _in_bounds(state: WorldState, position: Position) -> bool:
    return 0 <= position.x < state.width and 0 <= position.y < state.height
