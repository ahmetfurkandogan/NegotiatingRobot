"""Immutable, fail-closed simulation transitions."""

from dataclasses import dataclass, replace

from .constraints import validate_action
from .domain import (
    Action,
    LoadState,
    Obstacle,
    ObstacleKind,
    ObjectiveWeights,
    PlannerStatus,
    RobotStatus,
    WorldState,
)
from .planner import Decision, plan


_ENERGY_COSTS = {
    Action.MOVE_NORTH: 1.0,
    Action.MOVE_SOUTH: 1.0,
    Action.MOVE_WEST: 1.0,
    Action.MOVE_EAST: 1.0,
    Action.WAIT: 0.0,
    Action.PICKUP: 1.0,
    Action.DELIVER: 1.0,
}
_DIRECTIONS = (
    Action.MOVE_NORTH,
    Action.MOVE_EAST,
    Action.MOVE_SOUTH,
    Action.MOVE_WEST,
)


@dataclass(frozen=True, slots=True)
class CycleResult:
    """The planner decision and immutable snapshot after one simulation cycle."""

    decision: Decision
    state: WorldState

    @property
    def next_state(self) -> WorldState:
        """Readable alias for callers that model a cycle as a transition."""
        return self.state


def apply_action(state: WorldState, action: Action) -> WorldState:
    """Apply one validated action, returning the same snapshot on rejection."""
    if state.status is not PlannerStatus.READY:
        return state
    if not validate_action(state, action).safe:
        return state

    robot = state.robot
    if action in _DIRECTIONS:
        robot = replace(
            robot,
            position=robot.position.move(action),
            battery=robot.battery - _ENERGY_COSTS[action],
            status=RobotStatus.MOVING,
        )
    elif action is Action.PICKUP:
        robot = replace(
            robot,
            battery=robot.battery - _ENERGY_COSTS[action],
            load=LoadState.LOADED,
            status=RobotStatus.IDLE,
        )
    elif action is Action.DELIVER:
        robot = replace(
            robot,
            battery=robot.battery - _ENERGY_COSTS[action],
            load=LoadState.EMPTY,
            status=RobotStatus.COMPLETED,
        )
    else:
        robot = replace(
            robot,
            battery=robot.battery - _ENERGY_COSTS[action],
            status=RobotStatus.IDLE,
        )

    task = state.task
    status = state.status
    if action is Action.PICKUP:
        task = task.after_pickup()
    elif action is Action.DELIVER:
        task = task.after_delivery()
        status = PlannerStatus.COMPLETED

    return replace(
        state,
        robot=robot,
        task=task,
        status=status,
        time=state.time + 1,
        step=state.step + 1,
    )


def advance_dynamic_obstacles(state: WorldState) -> WorldState:
    """Advance dynamic obstacles deterministically from the current snapshot.

    The earlier domain API stores no scenario seed on ``WorldState``.  The
    stable step/position mix below is therefore the reproducible transition
    key available at this boundary; static obstacles and the robot never move.
    """
    if state.status is not PlannerStatus.READY:
        return state

    static_positions = {
        obstacle.position
        for obstacle in state.obstacles
        if obstacle.kind is ObstacleKind.STATIC
    }
    occupied = static_positions | {state.robot.position}
    advanced: set[Obstacle] = set()
    dynamic = sorted(
        (obstacle for obstacle in state.obstacles if obstacle.is_dynamic),
        key=lambda obstacle: (obstacle.position.x, obstacle.position.y),
    )
    for obstacle in dynamic:
        start = obstacle.position
        directions = tuple(
            _DIRECTIONS[(state.step + start.x * 3 + start.y * 5 + offset) % 4]
            for offset in range(4)
        )
        destination = start
        for direction in directions:
            candidate = start.move(direction)
            if (
                0 <= candidate.x < state.width
                and 0 <= candidate.y < state.height
                and candidate not in occupied
            ):
                destination = candidate
                break
        moved = Obstacle(destination, ObstacleKind.DYNAMIC)
        advanced.add(moved)
        occupied.add(destination)

    unchanged = {
        obstacle for obstacle in state.obstacles if obstacle.kind is ObstacleKind.STATIC
    }
    obstacles = frozenset(unchanged | advanced)
    if obstacles == state.obstacles:
        return state
    return replace(state, obstacles=obstacles)


def run_cycle(state: WorldState, weights: ObjectiveWeights) -> CycleResult:
    """Plan, apply the selected action, then advance dynamic obstacles."""
    decision = plan(state, weights)
    if decision.status is PlannerStatus.BLOCKED:
        if state.status is PlannerStatus.BLOCKED:
            return CycleResult(decision, state)
        blocked = replace(
            state,
            status=PlannerStatus.BLOCKED,
            robot=replace(state.robot, status=RobotStatus.BLOCKED),
        )
        return CycleResult(decision, blocked)
    if decision.status is PlannerStatus.COMPLETED:
        if state.status is PlannerStatus.COMPLETED:
            return CycleResult(decision, state)
        completed = replace(
            state,
            status=PlannerStatus.COMPLETED,
            robot=replace(state.robot, status=RobotStatus.COMPLETED),
        )
        return CycleResult(decision, completed)
    if decision.selected_action is None:
        return CycleResult(decision, state)
    after_action = apply_action(state, decision.selected_action)
    return CycleResult(decision, advance_dynamic_obstacles(after_action))
