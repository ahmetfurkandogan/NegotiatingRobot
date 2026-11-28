"""Deterministic soft-objective scoring and safe action selection."""

from dataclasses import dataclass
from typing import Mapping
from types import MappingProxyType

from .constraints import HardConstraintResult, generate_candidates, validate_action
from .domain import Action, ObjectiveWeights, PlannerStatus, TaskState, WorldState


OBJECTIVES = ("delivery", "time", "energy", "cost", "preference")
_ENERGY_COST = {
    Action.MOVE_NORTH: 1.0,
    Action.MOVE_SOUTH: 1.0,
    Action.MOVE_WEST: 1.0,
    Action.MOVE_EAST: 1.0,
    Action.WAIT: 0.0,
    Action.PICKUP: 1.0,
    Action.DELIVER: 1.0,
}


@dataclass(frozen=True, slots=True)
class CandidateEvaluation:
    """One candidate's safety result and, when safe, its objective trace."""

    action: Action
    safety: HardConstraintResult
    objective_scores: Mapping[str, float]
    total_score: float

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "objective_scores", MappingProxyType(dict(self.objective_scores))
        )


@dataclass(frozen=True, slots=True)
class Decision:
    """Complete one-step planning result, including rejected candidates."""

    status: PlannerStatus
    selected_action: Action | None
    evaluations: tuple[CandidateEvaluation, ...]
    explanation_facts: Mapping[str, object]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "explanation_facts", MappingProxyType(dict(self.explanation_facts))
        )


def score_action(
    state: WorldState, action: Action, weights: ObjectiveWeights
) -> CandidateEvaluation:
    """Validate and score one action; rejected actions receive no soft score."""
    safety = validate_action(state, action)
    if not safety.safe:
        return CandidateEvaluation(action, safety, {}, 0.0)

    scores = _objective_scores(state, action)
    weighted_total = sum(
        scores[name] * getattr(weights, name) for name in OBJECTIVES
    )
    return CandidateEvaluation(action, safety, scores, weighted_total)


def plan(state: WorldState, weights: ObjectiveWeights) -> Decision:
    """Return the highest-scoring safe action with enum-order tie-breaking."""
    if state.status is PlannerStatus.BLOCKED:
        return Decision(
            PlannerStatus.BLOCKED,
            None,
            (),
            {"state_valid": True, "state_status": PlannerStatus.BLOCKED.value},
        )

    validation_errors = state.validate()
    if validation_errors:
        return Decision(
            PlannerStatus.BLOCKED,
            None,
            (),
            {"state_valid": False, "validation_errors": validation_errors},
        )
    if state.task.state is TaskState.DELIVERED:
        return Decision(
            PlannerStatus.COMPLETED,
            None,
            (),
            {"state_valid": True, "task_state": TaskState.DELIVERED.value},
        )

    evaluations = tuple(
        score_action(state, action, weights) for action in generate_candidates(state)
    )
    safe = tuple(evaluation for evaluation in evaluations if evaluation.safety.safe)
    if not safe:
        return Decision(
            PlannerStatus.BLOCKED,
            None,
            evaluations,
            {
                "state_valid": True,
                "safe_candidate_count": 0,
                "rejected_reason_codes": tuple(
                    evaluation.safety.reason_code for evaluation in evaluations
                ),
            },
        )

    selected = max(safe, key=lambda evaluation: evaluation.total_score)
    return Decision(
        PlannerStatus.READY,
        selected.action,
        evaluations,
        {
            "state_valid": True,
            "safe_candidate_count": len(safe),
            "selected_score": selected.total_score,
            "tie_break": "Action enum order",
            "selected_objective_scores": selected.objective_scores,
            "selected_safety_reason_code": selected.safety.reason_code,
        },
    )


def _objective_scores(state: WorldState, action: Action) -> dict[str, float]:
    energy_cost = _ENERGY_COST[action]
    energy_capacity = max(1.0, state.robot.battery)
    energy = max(0.0, 1.0 - energy_cost / energy_capacity)

    target = state.task.pickup if state.task.state is TaskState.PENDING else state.task.delivery
    current_distance = _distance(state.robot.position.x, state.robot.position.y, target.x, target.y)
    next_position = state.robot.position.move(action)
    next_distance = _distance(next_position.x, next_position.y, target.x, target.y)
    delivery = 1.0 if action in (Action.PICKUP, Action.DELIVER) else float(next_distance < current_distance)

    time = 1.0 if action is not Action.WAIT else 0.0
    cost = energy
    return {
        "delivery": delivery,
        "time": time,
        "energy": energy,
        "cost": cost,
        "preference": energy,
    }


def _distance(x: int, y: int, target_x: int, target_y: int) -> int:
    return abs(x - target_x) + abs(y - target_y)
