from dataclasses import FrozenInstanceError

import pytest

from negotiating_robot.domain import (
    Action,
    LoadState,
    Obstacle,
    ObstacleKind,
    ObjectiveWeights,
    PlannerStatus,
    Position,
    RobotState,
    RobotStatus,
    Scenario,
    Task,
    TaskState,
    WorldState,
)


def test_position_moves_in_each_cardinal_direction_and_waits() -> None:
    origin = Position(2, 3)

    assert origin.move(Action.MOVE_NORTH) == Position(2, 2)
    assert origin.move(Action.MOVE_SOUTH) == Position(2, 4)
    assert origin.move(Action.MOVE_WEST) == Position(1, 3)
    assert origin.move(Action.MOVE_EAST) == Position(3, 3)
    assert origin.move(Action.WAIT) == origin


def test_actions_are_bounded_and_have_stable_order() -> None:
    assert tuple(Action) == (
        Action.MOVE_NORTH,
        Action.MOVE_SOUTH,
        Action.MOVE_WEST,
        Action.MOVE_EAST,
        Action.WAIT,
        Action.PICKUP,
        Action.DELIVER,
    )


def test_pickup_delivery_task_states_are_explicit() -> None:
    task = Task(pickup=Position(1, 1), delivery=Position(3, 4))

    assert task.state is TaskState.PENDING
    picked_up = task.after_pickup()
    assert picked_up.state is TaskState.PICKED_UP
    assert picked_up.after_delivery().state is TaskState.DELIVERED


def test_task_transitions_reject_invalid_lifecycle_order() -> None:
    task = Task(pickup=Position(1, 1), delivery=Position(3, 4))

    with pytest.raises(ValueError, match="pickup"):
        task.after_delivery()
    with pytest.raises(ValueError, match="delivered"):
        task.after_pickup().after_delivery().after_pickup()


def test_world_snapshot_is_immutable_and_collections_are_immutable() -> None:
    obstacles = {Obstacle(position=Position(1, 2))}
    world = WorldState(
        width=5,
        height=5,
        robot=RobotState(position=Position(0, 0), battery=10),
        task=Task(pickup=Position(1, 1), delivery=Position(2, 2)),
        obstacles=obstacles,
    )

    assert isinstance(world.obstacles, frozenset)
    obstacles.add(Obstacle(position=Position(3, 3)))
    assert world.obstacles == frozenset({Obstacle(position=Position(1, 2))})
    with pytest.raises(FrozenInstanceError):
        world.width = 6


def test_negative_battery_is_invalid() -> None:
    world = WorldState(
        width=5,
        height=5,
        robot=RobotState(position=Position(0, 0), battery=-1),
        task=Task(pickup=Position(1, 1), delivery=Position(2, 2)),
    )

    assert "robot battery must be non-negative" in world.validate()


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_battery_must_be_finite(value: float) -> None:
    world = WorldState(
        width=5,
        height=5,
        robot=RobotState(position=Position(0, 0), battery=value),
        task=Task(pickup=Position(1, 1), delivery=Position(2, 2)),
    )

    assert "robot battery must be finite" in world.validate()


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_battery_reserve_must_be_finite(value: float) -> None:
    world = WorldState(
        width=5,
        height=5,
        robot=RobotState(position=Position(0, 0), battery=5),
        task=Task(pickup=Position(1, 1), delivery=Position(2, 2)),
        battery_reserve=value,
    )

    assert "battery reserve must be finite" in world.validate()


def test_battery_must_cover_configured_reserve() -> None:
    world = WorldState(
        width=5,
        height=5,
        robot=RobotState(position=Position(0, 0), battery=1),
        task=Task(pickup=Position(1, 1), delivery=Position(2, 2)),
        battery_reserve=2,
    )

    assert "robot battery must cover battery reserve" in world.validate()


@pytest.mark.parametrize("kind", [ObstacleKind.STATIC, ObstacleKind.DYNAMIC])
def test_robot_cannot_start_on_an_obstacle(kind: ObstacleKind) -> None:
    world = WorldState(
        width=3,
        height=3,
        robot=RobotState(position=Position(1, 1), battery=5),
        task=Task(pickup=Position(0, 0), delivery=Position(2, 2)),
        obstacles=frozenset({Obstacle(Position(1, 1), kind)}),
    )

    assert "robot position must not overlap an obstacle" in world.validate()


def test_scenario_contains_immutable_world_and_preferences() -> None:
    scenario = Scenario(
        name="demo",
        initial_state=WorldState(
            width=3,
            height=3,
            robot=RobotState(position=Position(0, 0), battery=4),
            task=Task(pickup=Position(0, 1), delivery=Position(2, 2)),
        ),
        weights=ObjectiveWeights(),
        seed=7,
    )

    assert scenario.initial_state.robot.load is LoadState.EMPTY
    assert scenario.initial_state.robot.status is RobotStatus.IDLE
    assert scenario.initial_state.status is PlannerStatus.READY
    assert scenario.seed == 7


def test_world_state_carries_optional_deterministic_seed() -> None:
    state = WorldState(
        width=3,
        height=3,
        robot=RobotState(position=Position(0, 0), battery=4),
        task=Task(pickup=Position(0, 1), delivery=Position(2, 2)),
        seed=7,
    )

    assert state.seed == 7
