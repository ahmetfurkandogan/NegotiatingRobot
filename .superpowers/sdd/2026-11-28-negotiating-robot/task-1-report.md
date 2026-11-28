# Task 1 Report: Project Bootstrap and Domain Model

## Status

Implemented Task 1. The repository now has a Python 3.12+ package, an immutable domain model, focused unit coverage, and pytest configuration for the `src` layout.

## Delivered files

- `pyproject.toml`
  - Declares the `negotiating-robot` package and Python `>=3.12` requirement.
  - Configures setuptools package discovery and pytest's `src` import path.
- `src/negotiating_robot/__init__.py`
  - Exports the public domain types.
- `src/negotiating_robot/domain.py`
  - Defines frozen, slotted dataclasses for `Position`, `RobotState`, `Task`, `Obstacle`, `WorldState`, `ObjectiveWeights`, and `Scenario`.
  - Defines bounded enums for actions, load, robot, task, obstacle, and planner states.
  - Uses `frozenset` for world obstacles and tuple-based validation results.
  - Provides `WorldState.validate() -> tuple[str, ...]` for structural checks including dimensions, bounds, battery, reserve, clock, step, and deadline values.
- `tests/unit/test_domain.py`
  - Covers cardinal movement and waiting, stable action order, pickup/delivery task states, frozen snapshots, immutable obstacle collections, negative battery validation, and scenario defaults.

## Design decisions

- Coordinates use conventional `x/y` semantics: north and south change `y`; west and east change `x`.
- `Action` iteration order is explicit and stable: north, south, west, east, wait, pickup, deliver.
- Task state transitions are represented as new values through `after_pickup()` and `after_delivery()`; the original task remains unchanged.
- Structural validation reports errors rather than raising, allowing later planner/simulator layers to reject invalid snapshots at their boundaries.
- No candidate generation, safety scoring, planning, simulation, obstacle movement, or CLI behavior was added.

## Verification

- Focused: `pytest tests/unit/test_domain.py -q` — 6 passed.
- Full current suite: `pytest -q` — 6 passed.
- `git diff --check` — clean.

## Concerns / follow-up

- The task brief specifies public type names and behavior but does not prescribe every field name or default. The implementation follows the approved architecture and keeps the model intentionally small. Later tasks should consume these names consistently.
- The environment reports Python 3.13 during test execution; the package metadata targets the requested Python 3.12+ range.

## Review fixes

Three review findings were fixed in the existing domain layer:

1. `WorldState.__post_init__()` now copies any obstacle iterable into a `frozenset`, so mutating a caller-owned set after snapshot creation cannot change the snapshot.
2. `WorldState.validate()` now reports `robot battery must cover battery reserve` when battery is below the configured reserve.
3. `Task.after_pickup()` only accepts `PENDING`, and `Task.after_delivery()` only accepts `PICKED_UP`; invalid lifecycle transitions raise `ValueError`. The task-state test now exercises pickup followed by delivery and covers both invalid orders.

## Review-fix verification

Initial reproduction command and output:

```text
$ python - <<'PY'
... mutable obstacle set, battery=1/reserve=2, and invalid task transitions ...
PY
external_obstacle_mutation_visible= 1
reserve_validation= ()
pending_to_delivery= TaskState.DELIVERED
delivered_to_pickup= TaskState.PICKED_UP
```

Covering focused test command and output:

```text
$ pytest tests/unit/test_domain.py -q
........                                                                 [100%]
8 passed in 0.01s
```

Full test command and output:

```text
$ pytest -q
........                                                                 [100%]
8 passed in 0.01s
```

Additional review gate:

```text
$ git diff --check
(no output; clean)
```
