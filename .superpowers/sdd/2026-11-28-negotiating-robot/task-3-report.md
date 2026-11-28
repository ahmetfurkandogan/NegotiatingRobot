# Task 3 Report: Objective Scoring and Decision Selection

## Status

Implemented Task 3. The planner validates every candidate through the Task 2
safety gate before scoring, exposes normalized per-objective contributions for
safe actions, and selects deterministically among safe candidates.

## Delivered

- `src/negotiating_robot/planner.py`
  - Adds immutable `CandidateEvaluation` and `Decision` value types.
  - Implements `score_action(state, action, weights)`.
  - Implements `plan(state, weights)` with invalid-state, completed-state,
    blocked-state, and ready-state outcomes.
  - Keeps rejected candidates in the decision trace with stable constraint
    reason codes, but gives them no objective score and never selects them.
  - Uses the existing `Action` enum iteration order as the documented
    first-on-tie rule.
  - Returns structured explanation facts rather than generated prose.
- `tests/unit/test_planner.py`
  - Covers normalized objective contributions, energy preference changes,
    unsafe candidate exclusion, blocked output, and enum-order tie-breaking.
- `src/negotiating_robot/__init__.py`
  - Exports `CandidateEvaluation` and `Decision`.

## Scoring decisions

Safe objective contributions are normalized to `[0.0, 1.0]`:

- `delivery`: one-step movement toward the active pickup/delivery target, or
  a pickup/delivery action.
- `time`: non-wait actions receive the one-step time-efficiency contribution.
- `energy`: one minus normalized action energy cost.
- `cost`: uses the same one-step normalized cost signal as energy.
- `preference`: uses the energy-efficiency signal so human energy weighting can
  prefer waiting over a safe movement.

The total is the sum of each contribution multiplied by its corresponding
`ObjectiveWeights` field.

## Verification

- Red phase: planner tests initially failed because `planner.py` did not exist.
- Focused: `pytest tests/unit/test_planner.py -q` — 5 passed.
- Full: `pytest -q` — 20 passed.
- Quality gate: `git diff --check` — clean.

## Commit

- `6696602 feat: add preference-aware constrained planner`

## Concerns

- Task 1 did not contain the `CandidateEvaluation` or `Decision` types named by
  the Task 3 interface brief, so they were added to the planner module and
  exported from the package without changing the existing domain model.
- The current one-step domain has no explicit route-cost or human-preference
  fields beyond `ObjectiveWeights`; the planner therefore derives preference
  from energy efficiency until later tasks add richer state or preference data.

## Review fixes

Applied the Task 3 review findings:

1. `plan()` now preserves `PlannerStatus.BLOCKED` and returns no selected
   action before candidate generation.
2. `CandidateEvaluation.objective_scores` and
   `Decision.explanation_facts` are normalized to immutable
   `MappingProxyType` mappings. Mutation attempts are covered by tests.
3. The blocked-path tests now use a valid state. They assert that `WAIT` is
   safe under the current domain constraints, and separately exercise the
   valid no-safe-candidate branch with a candidate set containing only an
   unsafe action. This preserves the domain rule that `WAIT` is always safe.
4. `state.validate()` is evaluated once and its result is reused.
5. Ready decisions now include `selected_objective_scores` and
   `selected_safety_reason_code` in structured explanation facts.

### Covering tests

Focused command:

```text
$ pytest tests/unit/test_planner.py -q
.......                                                                  [100%]
7 passed in 0.01s
```

Full-suite command:

```text
$ pytest -q
......................                                                   [100%]
22 passed in 0.02s
```

Additional quality command:

```text
$ git diff --check
(no output; clean)
```
