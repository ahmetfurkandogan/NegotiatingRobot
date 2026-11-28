"""Command-line demonstration for the deterministic negotiating robot."""

import argparse
import json
from collections.abc import Mapping
from enum import Enum

from .scenarios import build_demo_scenarios, run_scenario


def main() -> int:
    scenarios = {scenario.name: scenario for scenario in build_demo_scenarios()}
    parser = argparse.ArgumentParser(description="Run a negotiating robot demo scenario")
    parser.add_argument("--scenario", choices=tuple(scenarios), required=True)
    args = parser.parse_args()

    result = run_scenario(scenarios[args.scenario])
    for step, decision in enumerate(result.traces):
        rejected = [
            {
                "action": evaluation.action.value,
                "reason_code": evaluation.safety.reason_code,
            }
            for evaluation in decision.evaluations
            if not evaluation.safety.safe
        ]
        selected = next(
            (
                evaluation
                for evaluation in decision.evaluations
                if evaluation.action is decision.selected_action
            ),
            None,
        )
        print(
            json.dumps(
                {
                    "scenario": result.scenario.name,
                    "step": step,
                    "status": decision.status.value,
                    "selected_action": (
                        decision.selected_action.value
                        if decision.selected_action is not None
                        else None
                    ),
                    "rejected": rejected,
                    "objective_contributions": (
                        dict(selected.objective_scores) if selected is not None else {}
                    ),
                    "facts": _json_safe(dict(decision.explanation_facts)),
                },
                sort_keys=True,
            )
        )
    print(json.dumps({"scenario": result.scenario.name, "final_outcome": result.outcome}, sort_keys=True))
    return 0


def _json_safe(value: object) -> object:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, tuple):
        return [_json_safe(item) for item in value]
    if isinstance(value, Mapping):
        return {key: _json_safe(item) for key, item in value.items()}
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    raise TypeError(f"cannot serialize trace value of type {type(value).__name__}")


if __name__ == "__main__":
    raise SystemExit(main())
