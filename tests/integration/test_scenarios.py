from negotiating_robot.domain import Action, PlannerStatus
from negotiating_robot.scenarios import build_demo_scenarios, run_scenario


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


def test_energy_preference_selects_a_safe_wait_and_is_reproducible() -> None:
    scenario = scenarios_by_name()["energy-preference"]

    first = run_scenario(scenario)
    second = run_scenario(scenario)

    assert first == second
    assert first.final_state.status is PlannerStatus.READY
    assert first.selected_actions == (Action.WAIT,)
    assert first.traces[0].selected_action is Action.WAIT
    assert first.traces[0].explanation_facts["selected_safety_reason_code"] == "SAFE"


def test_all_demo_runs_are_reproducible() -> None:
    for scenario in build_demo_scenarios():
        assert run_scenario(scenario) == run_scenario(scenario)
