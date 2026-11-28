# Negotiating Robot

Deterministic warehouse robot simulator that negotiates between safety, delivery progress, time, energy, movement cost, and human preferences.

## Philosophy

Automation is not blind obedience. The robot may trade speed, energy, or cost, but it may never trade away safety.

## Architecture

```text
Scenario
  ↓
Immutable world state
  ↓
Candidate action generator
  ↓
Hard safety gate
  ↓
Soft-objective scorer
  ↓
Decision and explanation trace
  ↓
Simulator transition
  ↓
Deterministic dynamic obstacles
```

The planner chooses one bounded action per cycle. The simulator applies it, advances dynamic obstacles, and replans from the new state.

## Safety Invariants

- Unsafe actions are never selectable.
- Safety constraints cannot be overridden by preferences.
- Invalid actions preserve the previous state.
- Battery never increases.
- Robot and obstacle positions cannot overlap.
- Every rejected action has a reason code.
- Every selected action has structured trace data.
- Same state, preferences, and seed produce the same result.

## Requirements

- Python 3.12+
- `pytest`

## Run

```bash
pytest -q
python -m negotiating_robot.cli --scenario safe-shortest
python -m negotiating_robot.cli --scenario blocked-shortcut
python -m negotiating_robot.cli --scenario energy-preference
```

## CLI Output Sample

```json
{
  "scenario": "blocked-shortcut",
  "selected_action": "MOVE_NORTH",
  "status": "READY",
  "facts": {
    "safe_candidate_count": 3,
    "selected_safety_reason_code": "SAFE",
    "tie_break": "Action enum order"
  },
  "rejected": [
    {"action": "MOVE_EAST", "reason_code": "BLOCKED_CELL"}
  ]
}
```

The final line reports the scenario result:

```text
{"final_outcome": "COMPLETED", "scenario": "blocked-shortcut"}
```

## Demo Scenarios

- `safe-shortest`: selects the direct safe route.
- `blocked-shortcut`: rejects a blocked shortcut and selects a safe detour.
- `energy-preference`: changes route selection through human energy preference.

## Project Structure

```text
src/negotiating_robot/
├── domain.py       # Immutable state and domain values
├── constraints.py  # Candidate generation and hard safety gate
├── planner.py      # Objective scoring and decision traces
├── simulator.py    # Fail-closed state transitions
├── scenarios.py    # Deterministic demonstrations
└── cli.py          # Command-line interface
```

## Status

MVP complete. Current scope is one robot, one pickup-delivery task, and a grid-world simulator. Multi-agent negotiation and reinforcement learning are planned extensions, not MVP dependencies.
