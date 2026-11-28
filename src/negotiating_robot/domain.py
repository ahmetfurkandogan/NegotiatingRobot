"""Data-only, immutable values shared by the planner and simulator."""

from dataclasses import dataclass, replace
from enum import Enum
from math import isfinite


class Action(str, Enum):
    MOVE_NORTH = "MOVE_NORTH"
    MOVE_SOUTH = "MOVE_SOUTH"
    MOVE_WEST = "MOVE_WEST"
    MOVE_EAST = "MOVE_EAST"
    WAIT = "WAIT"
    PICKUP = "PICKUP"
    DELIVER = "DELIVER"


class LoadState(str, Enum):
    EMPTY = "EMPTY"
    LOADED = "LOADED"


class RobotStatus(str, Enum):
    IDLE = "IDLE"
    MOVING = "MOVING"
    BLOCKED = "BLOCKED"
    COMPLETED = "COMPLETED"


class TaskState(str, Enum):
    PENDING = "PENDING"
    PICKED_UP = "PICKED_UP"
    DELIVERED = "DELIVERED"


class ObstacleKind(str, Enum):
    STATIC = "STATIC"
    DYNAMIC = "DYNAMIC"


class PlannerStatus(str, Enum):
    READY = "READY"
    BLOCKED = "BLOCKED"
    COMPLETED = "COMPLETED"


@dataclass(frozen=True, slots=True)
class Position:
    x: int
    y: int

    def move(self, action: Action) -> "Position":
        offsets = {
            Action.MOVE_NORTH: (0, -1), Action.MOVE_SOUTH: (0, 1),
            Action.MOVE_WEST: (-1, 0), Action.MOVE_EAST: (1, 0),
        }
        dx, dy = offsets.get(action, (0, 0))
        return Position(self.x + dx, self.y + dy)


@dataclass(frozen=True, slots=True)
class RobotState:
    position: Position
    battery: float
    load: LoadState = LoadState.EMPTY
    status: RobotStatus = RobotStatus.IDLE


@dataclass(frozen=True, slots=True)
class Task:
    pickup: Position
    delivery: Position
    state: TaskState = TaskState.PENDING
    deadline: int | None = None

    def after_pickup(self) -> "Task":
        if self.state is not TaskState.PENDING:
            raise ValueError(
                f"pickup is only valid for a pending task, not {self.state.value.lower()}"
            )
        return replace(self, state=TaskState.PICKED_UP)

    def after_delivery(self) -> "Task":
        if self.state is not TaskState.PICKED_UP:
            raise ValueError(
                f"delivery is only valid after pickup, not for a {self.state.value.lower()} task"
            )
        return replace(self, state=TaskState.DELIVERED)


@dataclass(frozen=True, slots=True)
class Obstacle:
    position: Position
    kind: ObstacleKind = ObstacleKind.STATIC

    @property
    def is_dynamic(self) -> bool:
        return self.kind is ObstacleKind.DYNAMIC


@dataclass(frozen=True, slots=True)
class ObjectiveWeights:
    delivery: float = 1.0
    time: float = 1.0
    energy: float = 1.0
    cost: float = 1.0
    preference: float = 1.0


@dataclass(frozen=True, slots=True)
class WorldState:
    width: int
    height: int
    robot: RobotState
    task: Task
    obstacles: frozenset[Obstacle] = frozenset()
    status: PlannerStatus = PlannerStatus.READY
    time: int = 0
    step: int = 0
    battery_reserve: float = 0.0
    seed: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "obstacles", frozenset(self.obstacles))

    def validate(self) -> tuple[str, ...]:
        errors: list[str] = []
        if self.width <= 0:
            errors.append("world width must be positive")
        if self.height <= 0:
            errors.append("world height must be positive")
        battery_is_finite = isfinite(self.robot.battery)
        reserve_is_finite = isfinite(self.battery_reserve)
        if not battery_is_finite:
            errors.append("robot battery must be finite")
        elif self.robot.battery < 0:
            errors.append("robot battery must be non-negative")
        if not reserve_is_finite:
            errors.append("battery reserve must be finite")
        elif self.battery_reserve < 0:
            errors.append("battery reserve must be non-negative")
        if (
            battery_is_finite
            and reserve_is_finite
            and self.robot.battery < self.battery_reserve
        ):
            errors.append("robot battery must cover battery reserve")
        if self.time < 0:
            errors.append("world time must be non-negative")
        if self.step < 0:
            errors.append("world step must be non-negative")
        for label, position in (("robot position", self.robot.position),
                                ("pickup position", self.task.pickup),
                                ("delivery position", self.task.delivery)):
            if not self._in_bounds(position):
                errors.append(f"{label} must be inside the world")
        for obstacle in self.obstacles:
            if not self._in_bounds(obstacle.position):
                errors.append("obstacle position must be inside the world")
        if any(
            obstacle.position == self.robot.position for obstacle in self.obstacles
        ):
            errors.append("robot position must not overlap an obstacle")
        if self.task.deadline is not None and self.task.deadline < 0:
            errors.append("task deadline must be non-negative")
        return tuple(errors)

    def _in_bounds(self, position: Position) -> bool:
        return 0 <= position.x < self.width and 0 <= position.y < self.height


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    initial_state: WorldState
    weights: ObjectiveWeights = ObjectiveWeights()
    seed: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "initial_state",
            replace(self.initial_state, seed=self.seed),
        )
