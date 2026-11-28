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
    assert task.after_pickup().state is TaskState.PICKED_UP
    assert task.after_delivery().state is TaskState.DELIVERED


def test_world_snapshot_is_immutable_and_collections_are_immutable() -> None:
    world = WorldState(
        width=5,
        height=5,
        robot=RobotState(position=Position(0, 0), battery=10),
        task=Task(pickup=Position(1, 1), delivery=Position(2, 2)),
        obstacles=frozenset({Obstacle(position=Position(1, 2))}),
    )

    assert isinstance(world.obstacles, frozenset)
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
