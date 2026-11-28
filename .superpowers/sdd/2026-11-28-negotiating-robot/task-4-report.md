# Task 4 Report: Simulator Transition and Dynamic Obstacles

## Status

Implemented Task 4. The simulator now applies only safety-validated immutable
transitions, advances dynamic obstacles deterministically, and coordinates one
planner/action/obstacle cycle without mixing transition logic into planning.

## Delivered files

- `src/negotiating_robot/simulator.py`
  - Adds `apply_action(state, action) -> WorldState`.
  - Revalidates every action at the simulator boundary through
    `validate_action`.
  - Preserves the exact prior object for invalid actions and for already
    blocked or completed states.
  - Applies movement, wait, pickup, and delivery energy/time/step updates.
  - Updates load and task lifecycle state for pickup and delivery.
  - Marks successful delivery as both planner `COMPLETED` and robot
    `COMPLETED`.
  - Adds `advance_dynamic_obstacles(state) -> WorldState`, retaining static
    obstacles and avoiding the robot, static cells, and other dynamic
    obstacles.
  - Adds immutable `CycleResult` with `decision`, `state`, and a `next_state`
    alias.
  - Adds `run_cycle(state, weights) -> CycleResult`; it plans first, applies
    the selected robot action, then advances obstacles.
  - Represents newly discovered blocked/completed outcomes without advancing
    the simulation clock.
- `tests/unit/test_simulator.py`
  - Covers movement position, energy, time, step, and robot status.
  - Covers pickup and delivery lifecycle/load transitions.
  - Covers deterministic obstacle movement and static-obstacle preservation.
  - Covers identity preservation for invalid actions.
  - Covers blocked/completed immobility and cycle ordering.

## Transition decisions

- Movement, pickup, and delivery each cost `1.0` energy; wait costs `0.0`,
  matching the Task 2 safety gate.
- Valid actions increment both `time` and `step` by one.
- Dynamic obstacles move after the robot action. Candidate directions are
  derived from the current step and obstacle coordinates, tried in a stable
  order, and accepted only when in bounds and unoccupied.
- Planner terminal outcomes become explicit simulator statuses without
  fabricating an action.

## Verification

Focused command:

```text
$ pytest tests/unit/test_simulator.py -q
......                                                                   [100%]
6 passed in 0.01s
```

Full-suite command:

```text
$ pytest -q
............................                                             [100%]
28 passed in 0.01s
```

Additional quality command:

```text
$ git diff --check
(no output; clean)
```

## Commit

- `c3a76f5 feat: add deterministic warehouse simulation`

## Concerns

- The existing `WorldState` interface does not contain a scenario seed, while
  the Task 4 brief refers to seed-and-step obstacle motion and the required
  transition functions accept only `WorldState`. The implementation uses the
  stable step/position/geometry inputs available at that boundary. Adding a
  seed field or passing `Scenario` into the transition API would require an
  earlier-domain interface change.
- Generated `__pycache__` directories were already untracked in the working
  tree and were intentionally excluded from the commit.

## Review Fix Report

### Status

Applied the Task 4 review fixes in the follow-up review-fix commit.

### Fixes

- Added optional immutable `seed: int = 0` to `WorldState`.
- Included `WorldState.seed` in dynamic-obstacle direction selection alongside
  step and obstacle position.
- Centralized action energy costs as immutable `ACTION_ENERGY_COSTS` in
  `constraints.py`; both safety validation, planner scoring, and simulator
  transitions now consume that table.
- Replaced implementation-only determinism checks with explicit expected
  positions for seeds `1` and `999`, plus a differing-seed assertion.
- Added domain coverage proving a `WorldState` carries an explicit seed.

### Covering tests

Focused command:

```text
$ pytest tests/unit/test_simulator.py -q
......                                                                   [100%]
6 passed in 0.01s
```

Full command:

```text
$ pytest -q
.............................                                            [100%]
29 passed in 0.02s
```

Quality command:

```text
$ git diff --check
(no output; clean)
```

### Remaining concern

`Scenario.seed` remains separate from `WorldState.seed` for backward
compatibility. Scenario construction can populate the new state field when
the scenario runner is introduced; direct simulator callers can set the
immutable state seed now.

## Second Review Fix Report

### Status

Closed the remaining scenario-seed propagation finding with the smallest
ownership change: `Scenario` now normalizes `initial_state.seed` from its own
`seed` during immutable construction. Simulator interfaces are unchanged.

### Fix and regression coverage

- Added `Scenario.__post_init__()` to replace the initial snapshot with the
  scenario seed.
- Added a scenario-level test covering seeds `1` and `999`, their propagated
  initial-state values, and their explicit expected obstacle positions after
  one wait/action transition.
- Preserved the existing exact-position and same-input repeatability tests.

### Covering tests

Focused command:

```text
$ pytest tests/unit/test_simulator.py -q
.......                                                                  [100%]
7 passed in 0.01s
```

Full command:

```text
$ pytest -q
..............................                                           [100%]
30 passed in 0.01s
```

Quality command:

```text
$ git diff --check
(no output; clean)
```
