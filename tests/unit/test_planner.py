import pytest
from dataclasses import replace

from negotiating_robot.domain import (
    Action,
    ObjectiveWeights,
    Obstacle,
    PlannerStatus,
    Position,
    RobotState,
    Task,
    WorldState,
)
from negotiating_robot import planner as planner_module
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


def test_deadline_time_score_rewards_earlier_delivery_and_reflects_pressure() -> None:
    state = make_state(
        task=Task(Position(0, 0), Position(2, 2), deadline=10),
        time=0,
    )
    north = score_action(state, Action.MOVE_NORTH, ObjectiveWeights())
    wait = score_action(state, Action.WAIT, ObjectiveWeights())
    away = score_action(state, Action.MOVE_SOUTH, ObjectiveWeights())
    later_deadline = score_action(
        replace(state, task=replace(state.task, deadline=100)),
        Action.MOVE_NORTH,
        ObjectiveWeights(),
    )
    later_now = score_action(
        replace(state, time=5), Action.MOVE_NORTH, ObjectiveWeights()
    )

    assert 0.0 <= north.objective_scores["time"] <= 1.0
    assert north.objective_scores["time"] > wait.objective_scores["time"]
    assert wait.objective_scores["time"] > away.objective_scores["time"]
    assert later_deadline.objective_scores["time"] > north.objective_scores["time"]
    assert later_now.objective_scores["time"] < north.objective_scores["time"]


def test_time_score_uses_projected_delivery_time_without_a_deadline() -> None:
    state = make_state()
    toward = score_action(state, Action.MOVE_NORTH, ObjectiveWeights())
    wait = score_action(state, Action.WAIT, ObjectiveWeights())
    away = score_action(state, Action.MOVE_SOUTH, ObjectiveWeights())

    assert 0.0 <= toward.objective_scores["time"] <= 1.0
    assert toward.objective_scores["time"] > wait.objective_scores["time"]
    assert wait.objective_scores["time"] > away.objective_scores["time"]


def test_cost_contribution_uses_movement_cost_separately_from_energy() -> None:
    state = make_state()
    move = score_action(state, Action.MOVE_EAST, ObjectiveWeights())
    wait = score_action(state, Action.WAIT, ObjectiveWeights())

    assert move.objective_scores["cost"] != move.objective_scores["energy"]
    assert move.objective_scores["cost"] < wait.objective_scores["cost"]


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


def test_no_unsafe_candidate_can_be_selected() -> None:
    states = (
        make_state(robot=RobotState(position=Position(0, 0), battery=5)),
        make_state(obstacles=frozenset({Obstacle(position=Position(1, 0))})),
        make_state(
            robot=RobotState(position=Position(1, 1), battery=2),
            battery_reserve=2,
        ),
    )

    for state in states:
        decision = plan(state, ObjectiveWeights())

        if decision.selected_action is not None:
            selected = next(
                evaluation
                for evaluation in decision.evaluations
                if evaluation.action is decision.selected_action
            )
            assert selected.safety.safe is True
        assert all(
            evaluation.action is not decision.selected_action
            for evaluation in decision.evaluations
            if not evaluation.safety.safe
        )


def test_rejected_candidates_have_reason_codes_and_no_objective_trace() -> None:
    decision = plan(
        make_state(robot=RobotState(position=Position(0, 0), battery=5)),
        ObjectiveWeights(),
    )

    rejected = [evaluation for evaluation in decision.evaluations if not evaluation.safety.safe]

    assert rejected
    assert all(evaluation.safety.reason_code for evaluation in rejected)
    assert all(evaluation.objective_scores == {} for evaluation in rejected)


def test_selected_action_has_complete_trace_data() -> None:
    decision = plan(make_state(), ObjectiveWeights())

    assert decision.selected_action is not None
    selected = next(
        evaluation
        for evaluation in decision.evaluations
        if evaluation.action is decision.selected_action
    )
    assert selected.safety.safe is True
    assert selected.safety.reason_code == "SAFE"
    assert set(selected.objective_scores) == {
        "delivery", "time", "energy", "cost", "preference"
    }
    assert decision.explanation_facts["selected_objective_scores"] == selected.objective_scores


def test_blocked_state_preserves_blocked_status_without_selection() -> None:
    state = make_state(status=PlannerStatus.BLOCKED)
    decision = plan(state, ObjectiveWeights())

    assert decision.status is PlannerStatus.BLOCKED
    assert decision.selected_action is None


def test_valid_state_has_safe_wait_and_no_safe_candidate_set_blocks(monkeypatch) -> None:
    state = make_state()
    assert planner_module.validate_action(state, Action.WAIT).safe is True

    monkeypatch.setattr(
        planner_module,
        "generate_candidates",
        lambda _: (Action.MOVE_NORTH,),
    )
    blocked = plan(
        make_state(robot=RobotState(position=Position(0, 0), battery=5)),
        ObjectiveWeights(),
    )

    assert blocked.status is PlannerStatus.BLOCKED
    assert blocked.selected_action is None


def test_trace_mappings_are_immutable() -> None:
    evaluation = score_action(make_state(), Action.WAIT, ObjectiveWeights())
    decision = plan(make_state(), ObjectiveWeights())

    with pytest.raises(TypeError):
        evaluation.objective_scores["energy"] = 0.0
    with pytest.raises(TypeError):
        decision.explanation_facts["new_fact"] = True


def test_equal_scores_use_action_enum_order() -> None:
    decision = plan(
        make_state(),
        ObjectiveWeights(delivery=0.0, time=0.0, energy=0.0, cost=0.0, preference=0.0),
    )

    assert decision.selected_action is Action.MOVE_NORTH
    assert decision.explanation_facts["tie_break"] == "Action enum order"
    assert decision.explanation_facts["selected_safety_reason_code"] == "SAFE"
    assert decision.explanation_facts["selected_objective_scores"] == next(
        evaluation.objective_scores
        for evaluation in decision.evaluations
        if evaluation.action is Action.MOVE_NORTH
    )
