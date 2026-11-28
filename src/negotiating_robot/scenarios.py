"""Small deterministic scenarios used by integration tests and the CLI demo."""

from dataclasses import dataclass

from .domain import (
    Action,
    Obstacle,
    ObstacleKind,
    ObjectiveWeights,
    Position,
    RobotState,
    Scenario,
    Task,
    WorldState,
)
from .planner import Decision
from .simulator import run_cycle


@dataclass(frozen=True, slots=True)
class ScenarioResult:
    """Complete immutable output from one deterministic scenario run."""

    scenario: Scenario
    traces: tuple[Decision, ...]
    final_state: WorldState
    horizon_reached: bool = False

    @property
    def decisions(self) -> tuple[Decision, ...]:
        """Compatibility-friendly name for the ordered decision trace."""
        return self.traces

    @property
    def selected_actions(self) -> tuple[Action, ...]:
        return tuple(
            decision.selected_action
            for decision in self.traces
            if decision.selected_action is not None
        )

    @property
    def outcome(self) -> str:
        if self.horizon_reached:
            return "HORIZON_REACHED"
        return self.final_state.status.value


def build_demo_scenarios() -> tuple[Scenario, ...]:
    """Build the three named, single-robot/single-task demo scenarios."""
    return (
        Scenario(
            name="safe-shortest",
            initial_state=_state(
                robot_position=Position(0, 0),
                pickup=Position(2, 0),
                delivery=Position(2, 1),
            ),
            seed=11,
        ),
        Scenario(
            name="blocked-shortcut",
            initial_state=_state(
                robot_position=Position(0, 1),
                pickup=Position(2, 0),
                delivery=Position(2, 1),
                obstacles=frozenset(
                    {Obstacle(Position(1, 1), ObstacleKind.STATIC)}
                ),
            ),
            seed=23,
        ),
        Scenario(
            name="energy-preference",
            initial_state=_state(
                robot_position=Position(1, 1),
                pickup=Position(2, 0),
                delivery=Position(2, 0),
            ),
            weights=ObjectiveWeights(delivery=2.0, time=4.0, preference=60.0),
            seed=37,
        ),
    )


def run_scenario(scenario: Scenario) -> ScenarioResult:
    """Run a scenario until completion/blocking or its bounded demo horizon."""
    state = scenario.initial_state
    traces: list[Decision] = []
    for _ in range(128):
        result = run_cycle(state, scenario.weights)
        traces.append(result.decision)
        state = result.state
        if state.status.value in {"COMPLETED", "BLOCKED"}:
            break
    else:
        return ScenarioResult(scenario, tuple(traces), state, horizon_reached=True)
    return ScenarioResult(scenario, tuple(traces), state)


def _state(
    *,
    robot_position: Position,
    pickup: Position,
    delivery: Position,
    obstacles: frozenset[Obstacle] = frozenset(),
) -> WorldState:
    return WorldState(
        width=3,
        height=3,
        robot=RobotState(position=robot_position, battery=20.0),
        task=Task(pickup=pickup, delivery=delivery),
        obstacles=obstacles,
    )
