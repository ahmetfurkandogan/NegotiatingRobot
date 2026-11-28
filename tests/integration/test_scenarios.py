from dataclasses import replace

from negotiating_robot.domain import (
    Action,
    Obstacle,
    ObstacleKind,
    ObjectiveWeights,
    PlannerStatus,
    Position,
    RobotState,
    Scenario,
    Task,
    WorldState,
)
from negotiating_robot.scenarios import build_demo_scenarios, run_scenario
from negotiating_robot.simulator import run_cycle


def scenarios_by_name():
    return {scenario.name: scenario for scenario in build_demo_scenarios()}


def test_demo_scenarios_have_the_required_names_and_seeded_states() -> None:
    scenarios = scenarios_by_name()

    assert set(scenarios) == {
        "safe-shortest",
        "blocked-shortcut",
        "energy-preference",
    }
    assert all(
        scenario.initial_state.seed == scenario.seed
        for scenario in scenarios.values()
    )


def test_safe_shortest_route_completes_with_a_trace() -> None:
    result = run_scenario(scenarios_by_name()["safe-shortest"])

    assert result.final_state.status is PlannerStatus.COMPLETED
    assert result.final_state.task.state.value == "DELIVERED"
    assert result.selected_actions[:2] == (Action.MOVE_EAST, Action.MOVE_EAST)
    assert all(trace.selected_action is not None for trace in result.traces)
    assert all(trace.explanation_facts for trace in result.traces)


def test_blocked_shortcut_selects_the_safe_detour() -> None:
    result = run_scenario(scenarios_by_name()["blocked-shortcut"])

    assert result.final_state.status is PlannerStatus.COMPLETED
    assert result.selected_actions[0] is Action.MOVE_NORTH
    assert any(
        evaluation.action is Action.MOVE_EAST
        and not evaluation.safety.safe
        and evaluation.safety.reason_code == "BLOCKED_CELL"
        for evaluation in result.traces[0].evaluations
    )
    assert any(action is Action.MOVE_SOUTH for action in result.selected_actions)


def test_energy_preference_changes_between_two_safe_routes() -> None:
    scenario = scenarios_by_name()["energy-preference"]
    delivery_focused = replace(
        scenario,
        weights=ObjectiveWeights(delivery=2.0, time=2.0, preference=-10.0),
    )
    energy_focused = replace(
        scenario,
        weights=ObjectiveWeights(delivery=2.0, time=4.0, preference=60.0),
    )

    first = run_scenario(delivery_focused)
    second = run_scenario(energy_focused)

    assert first.final_state.status is PlannerStatus.COMPLETED
    assert second.final_state.status is PlannerStatus.COMPLETED
    assert not first.horizon_reached
    assert not second.horizon_reached
    assert first.selected_actions[0] is Action.MOVE_EAST
    assert second.selected_actions[0] is Action.MOVE_NORTH
    assert first == run_scenario(delivery_focused)
    assert second == run_scenario(energy_focused)
    assert first != second


def test_dynamic_obstacle_moves_after_action_and_changes_next_decision() -> None:
    scenario = Scenario(
        name="dynamic-trace",
        seed=3,
        initial_state=WorldState(
            width=3,
            height=3,
            robot=RobotState(position=Position(0, 1), battery=20.0),
            task=Task(pickup=Position(2, 1), delivery=Position(2, 2)),
            obstacles=frozenset(
                {Obstacle(Position(2, 0), ObstacleKind.DYNAMIC)}
            ),
        ),
    )

    first = run_cycle(scenario.initial_state, scenario.weights)
    second = run_cycle(first.state, scenario.weights)

    assert first.decision.selected_action is Action.MOVE_EAST
    assert first.state.robot.position == Position(1, 1)
    assert Obstacle(Position(2, 1), ObstacleKind.DYNAMIC) in first.state.obstacles
    east_next = next(
        evaluation
        for evaluation in second.decision.evaluations
        if evaluation.action is Action.MOVE_EAST
    )
    assert east_next.safety.reason_code == "COLLISION"


def test_all_demo_runs_are_reproducible() -> None:
    for scenario in build_demo_scenarios():
        result = run_scenario(scenario)
        assert result == run_scenario(scenario)
        assert result.final_state.status is PlannerStatus.COMPLETED
        assert not result.horizon_reached
        assert result.outcome == "COMPLETED"


def test_seeded_runs_match_including_actions_states_and_explanation_traces() -> None:
    for scenario in build_demo_scenarios():
        first = run_scenario(scenario)
        second = run_scenario(scenario)

        assert first == second
        assert first.selected_actions == second.selected_actions
        assert first.final_state == second.final_state
        assert first.traces == second.traces
        assert all(trace.explanation_facts for trace in first.traces)
        assert all(
            evaluation.safety.reason_code
            for trace in first.traces
            for evaluation in trace.evaluations
            if not evaluation.safety.safe
        )


def test_every_selected_scenario_action_matches_its_complete_evaluation_trace() -> None:
    for scenario in build_demo_scenarios():
        result = run_scenario(scenario)

        for decision in result.traces:
            if decision.selected_action is None:
                continue
            matches = [
                evaluation
                for evaluation in decision.evaluations
                if evaluation.action is decision.selected_action
            ]

            assert len(matches) == 1
            selected = matches[0]
            assert selected.safety.safe is True
            assert selected.safety.reason_code == "SAFE"
            assert decision.explanation_facts["selected_score"] == selected.total_score
            assert (
                decision.explanation_facts["selected_objective_scores"]
                == selected.objective_scores
            )
            assert (
                decision.explanation_facts["selected_safety_reason_code"]
                == selected.safety.reason_code
            )
