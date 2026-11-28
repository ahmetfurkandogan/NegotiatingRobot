from dataclasses import replace

from negotiating_robot.domain import (
    Action,
    ObjectiveWeights,
    PlannerStatus,
    Position,
    RobotState,
    Task,
    WorldState,
)
from negotiating_robot.planner import plan, score_action


def make_state(**changes: object) -> WorldState:
    state = WorldState(
        width=3,
        height=3,
        robot=RobotState(position=Position(1, 1), battery=5),
        task=Task(pickup=Position(0, 0), delivery=Position(2, 2)),
    )
    return replace(state, **changes)


def test_safe_action_exposes_normalized_objective_contributions() -> None:
    evaluation = score_action(
        make_state(),
        Action.MOVE_EAST,
        ObjectiveWeights(),
    )

    assert evaluation.safety.safe is True
    assert set(evaluation.objective_scores) == {
        "delivery", "time", "energy", "cost", "preference"
    }
    assert all(0.0 <= value <= 1.0 for value in evaluation.objective_scores.values())
    assert evaluation.total_score == sum(evaluation.objective_scores.values())


def test_energy_preference_can_choose_wait_over_a_safe_move() -> None:
    state = make_state()

    delivery_focused = plan(
        state,
        ObjectiveWeights(delivery=2.0, time=0.0, energy=0.0, cost=0.0, preference=0.0),
    )
    energy_focused = plan(
        state,
        ObjectiveWeights(delivery=0.0, time=0.0, energy=2.0, cost=0.0, preference=0.0),
    )

    assert delivery_focused.selected_action is Action.MOVE_NORTH
    assert energy_focused.selected_action is Action.WAIT


def test_unsafe_actions_are_traceable_but_never_selectable() -> None:
    state = make_state(robot=RobotState(position=Position(0, 0), battery=5))

    decision = plan(state, ObjectiveWeights())
    north = next(item for item in decision.evaluations if item.action is Action.MOVE_NORTH)

    assert north.safety.safe is False
    assert north.safety.reason_code == "OUT_OF_BOUNDS"
    assert north.action is not decision.selected_action
    assert all(item.safety.safe for item in decision.evaluations if item.action is decision.selected_action)


def test_no_safe_action_returns_blocked_without_selection() -> None:
    state = make_state(width=0)
    decision = plan(state, ObjectiveWeights())

    assert decision.status is PlannerStatus.BLOCKED
    assert decision.selected_action is None


def test_equal_scores_use_action_enum_order() -> None:
    decision = plan(
        make_state(),
        ObjectiveWeights(delivery=0.0, time=0.0, energy=0.0, cost=0.0, preference=0.0),
    )

    assert decision.selected_action is Action.MOVE_NORTH
    assert decision.explanation_facts["tie_break"] == "Action enum order"
