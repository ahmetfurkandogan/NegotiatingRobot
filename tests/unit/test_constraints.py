from dataclasses import replace

import pytest

from negotiating_robot.constraints import generate_candidates, validate_action
from negotiating_robot.domain import (
    Action,
    LoadState,
    Obstacle,
    ObstacleKind,
    Position,
    RobotState,
    Task,
    TaskState,
    WorldState,
)


def make_state(**changes: object) -> WorldState:
    state = WorldState(
        width=3,
        height=3,
        robot=RobotState(position=Position(1, 1), battery=5),
        task=Task(pickup=Position(0, 0), delivery=Position(2, 2)),
    )
    return replace(state, **changes)


def test_candidates_are_bounded_deterministic_and_follow_action_order() -> None:
    state = make_state()

    assert generate_candidates(state) == tuple(Action)
    assert generate_candidates(state) == generate_candidates(state)


def test_out_of_bounds_movement_is_rejected() -> None:
    state = make_state(robot=RobotState(position=Position(0, 0), battery=5))

    result = validate_action(state, Action.MOVE_NORTH)

    assert result.safe is False
    assert result.reason_code == "OUT_OF_BOUNDS"


def test_static_blocked_cell_and_dynamic_collision_are_rejected() -> None:
    blocked = make_state(
        obstacles=frozenset({Obstacle(position=Position(1, 0))}),
    )
    collision = make_state(
        obstacles=frozenset({
            Obstacle(position=Position(1, 0), kind=ObstacleKind.DYNAMIC),
        }),
    )

    assert validate_action(blocked, Action.MOVE_NORTH).reason_code == "BLOCKED_CELL"
    assert validate_action(collision, Action.MOVE_NORTH).reason_code == "COLLISION"


@pytest.mark.parametrize("kind", [ObstacleKind.STATIC, ObstacleKind.DYNAMIC])
def test_direct_validation_rejects_every_action_from_an_occupied_robot_state(
    kind: ObstacleKind,
) -> None:
    state = make_state(
        obstacles=frozenset({Obstacle(Position(1, 1), kind)}),
    )

    assert all(
        not validate_action(state, action).safe
        and validate_action(state, action).reason_code == "COLLISION"
        for action in Action
    )


def test_movement_requires_energy_above_the_configured_reserve() -> None:
    state = make_state(
        robot=RobotState(position=Position(1, 1), battery=2),
        battery_reserve=2,
    )

    result = validate_action(state, Action.MOVE_NORTH)

    assert result.safe is False
    assert result.reason_code == "INSUFFICIENT_ENERGY"


@pytest.mark.parametrize(
    ("battery", "reserve"),
    [
        (float("nan"), 0.0),
        (5.0, float("nan")),
        (float("inf"), 0.0),
        (5.0, float("inf")),
    ],
)
def test_direct_validation_rejects_nonfinite_energy_state(
    battery: float, reserve: float
) -> None:
    state = make_state(
        robot=RobotState(position=Position(1, 1), battery=battery),
        battery_reserve=reserve,
    )

    result = validate_action(state, Action.WAIT)

    assert result.safe is False
    assert result.reason_code == "INSUFFICIENT_ENERGY"


def test_pickup_and_delivery_require_position_and_valid_task_transition() -> None:
    pending = make_state(
        robot=RobotState(position=Position(0, 0), battery=5),
    )
    wrong_delivery = replace(
        pending,
        robot=RobotState(position=Position(0, 0), battery=5, load=LoadState.LOADED),
        task=Task(
            pickup=Position(0, 0), delivery=Position(2, 2), state=TaskState.PICKED_UP
        ),
    )

    assert validate_action(pending, Action.PICKUP).reason_code == "SAFE"
    assert validate_action(pending, Action.DELIVER).reason_code == "INVALID_TASK_TRANSITION"
    assert validate_action(wrong_delivery, Action.DELIVER).reason_code == "INVALID_TASK_TRANSITION"


def test_delivery_at_the_delivery_position_is_safe_after_pickup() -> None:
    state = make_state(
        robot=RobotState(
            position=Position(2, 2), battery=5, load=LoadState.LOADED
        ),
        task=Task(
            pickup=Position(0, 0), delivery=Position(2, 2), state=TaskState.PICKED_UP
        ),
    )

    result = validate_action(state, Action.DELIVER)

    assert result.safe is True
    assert result.reason_code == "SAFE"


def test_safety_gate_rejects_unsafe_action_before_any_objective_preference() -> None:
    state = make_state(
        obstacles=frozenset({Obstacle(position=Position(1, 0))}),
    )
    objective_order = (Action.MOVE_NORTH, Action.WAIT)

    safe_actions = tuple(
        action for action in objective_order if validate_action(state, action).safe
    )

    assert safe_actions == (Action.WAIT,)
    assert validate_action(state, Action.MOVE_NORTH).reason_code == "BLOCKED_CELL"


@pytest.mark.parametrize(
    ("state", "action", "expected_reason"),
    [
        (
            make_state(robot=RobotState(position=Position(0, 0), battery=5)),
            Action.MOVE_NORTH,
            "OUT_OF_BOUNDS",
        ),
        (
            make_state(
                obstacles=frozenset({Obstacle(position=Position(1, 0))}),
            ),
            Action.MOVE_NORTH,
            "BLOCKED_CELL",
        ),
        (
            make_state(
                robot=RobotState(position=Position(1, 1), battery=2),
                battery_reserve=2,
            ),
            Action.MOVE_EAST,
            "INSUFFICIENT_ENERGY",
        ),
        (
            make_state(robot=RobotState(position=Position(1, 1), battery=5)),
            Action.DELIVER,
            "INVALID_TASK_TRANSITION",
        ),
    ],
)
def test_rejected_candidates_always_expose_a_reason_code(
    state: WorldState, action: Action, expected_reason: str
) -> None:
    result = validate_action(state, action)

    assert result.safe is False
    assert result.reason_code == expected_reason
    assert result.reason_code
