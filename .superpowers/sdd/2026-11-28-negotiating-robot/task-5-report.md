# Task 5 Report: Scenarios, Reproducibility, and CLI Demonstration

## Status

Implemented Task 5. The repository now contains three deterministic, small
single-robot/single-pickup-delivery scenarios, a repeatable scenario runner,
and the supported module CLI:

```text
python -m negotiating_robot.cli --scenario <name>
```

## Delivered

- `src/negotiating_robot/scenarios.py`
  - Adds immutable `ScenarioResult` with ordered `Decision` traces and the
    final immutable `WorldState`.
  - Adds `build_demo_scenarios()` with the exact names `safe-shortest`,
    `blocked-shortcut`, and `energy-preference`.
  - Preserves scenario seed propagation through the existing `Scenario`
    interface.
  - Runs `run_cycle` repeatedly until completion/blocking or a bounded demo
    stopping condition.
- `src/negotiating_robot/cli.py`
  - Implements the required `--scenario` module command.
  - Prints JSON trace facts sourced from planner decisions: status, selected
    action, rejected action reason codes, objective contributions, and final
    outcome.
  - Serializes immutable mapping-based explanation facts without adding
    natural-language explanations.
- `tests/integration/test_scenarios.py`
  - Covers scenario names and seed propagation.
  - Covers safe completion, blocked-shortcut rejection and detour selection,
    energy-preference safe waiting, trace presence, and repeated-run equality.
- `.gitignore`
  - Ignores generated Python caches, pytest cache, and editable-install
    metadata.

No console-script entry point was added to `pyproject.toml`: the brief names
the module command as the supported path, and an additional entry point would
duplicate it.

## Scenario behavior

- `safe-shortest` completes the delivery using the direct safe route.
- `blocked-shortcut` rejects the static blocked shortcut with the existing
  `BLOCKED_CELL` reason code and completes via the north/east/east/south
  detour before pickup and delivery.
- `energy-preference` uses a high preference weight and selects the existing
  safe `WAIT` action. This is intentionally a one-cycle demonstration: the
  current planner’s energy preference distinguishes waiting from movement,
  but does not distinguish equal-cost cardinal movement directions.

## Verification

Red phase:

```text
pytest tests/integration/test_scenarios.py -q
ERROR: ModuleNotFoundError: No module named 'negotiating_robot.scenarios'
```

Focused integration tests:

```text
pytest tests/integration/test_scenarios.py -q
5 passed
```

Full suite:

```text
pytest -q
35 passed
```

Manual demos all completed successfully with the exact module command:

```text
python -m negotiating_robot.cli --scenario safe-shortest
python -m negotiating_robot.cli --scenario blocked-shortcut
python -m negotiating_robot.cli --scenario energy-preference
```

The blocked-shortcut output included the rejected `BLOCKED_CELL` action and
the selected safe detour. `git diff --check` was clean during self-review.

## Commits

- `7d4f243 feat: add reproducible scenarios and CLI demo`

## Concerns

- The energy-preference demonstration ends in `READY` after a safe `WAIT`, not
  `COMPLETED`, because the existing planner has no multi-step route memory and
  correctly keeps selecting the highest-weight energy-preserving action. The
  trace makes that choice explicit rather than fabricating completion.

## Review Fix Report

### Status

Closed the Task 5 review findings in commit `ac75dec`.

### Fixes

- Made the centralized `ACTION_ENERGY_COSTS` direction-sensitive while keeping
  all safety validation and simulator battery accounting on that same table:
  north `0.5`, south `1.1`, west `1.0`, east `1.5`.
- Rebuilt `energy-preference` as a completing route with two safe first moves.
  A lower, energy-averse preference weight selects east; a higher,
  energy-saving preference weight selects north. Both variants complete the
  pickup/delivery task.
- Removed the runner’s special `WAIT` stop. `run_scenario()` now continues
  until `COMPLETED`, `BLOCKED`, or the explicit 128-cycle bound.
- Added immutable `ScenarioResult.horizon_reached`; `outcome` reports
  `HORIZON_REACHED` when the bound is exhausted.
- Added integration coverage that proves dynamic obstacle movement occurs
  after the first robot action and that the moved obstacle produces a
  `COLLISION` rejection in the next cycle.
- Made CLI `_json_safe()` serialize `Enum.value` explicitly and raise a clear
  `TypeError` for unsupported trace values.

### Covering tests and demonstrations

Focused integration command and output:

```text
$ pytest tests/integration/test_scenarios.py -q
......                                                                   [100%]
6 passed in 0.01s
```

Full suite command and output:

```text
$ pytest -q
....................................                                     [100%]
36 passed in 0.02s
```

All three required CLI commands were run:

```text
$ python -m negotiating_robot.cli --scenario safe-shortest
{"final_outcome": "COMPLETED", "scenario": "safe-shortest"}

$ python -m negotiating_robot.cli --scenario blocked-shortcut
{"final_outcome": "COMPLETED", "scenario": "blocked-shortcut"}

$ python -m negotiating_robot.cli --scenario energy-preference
{"final_outcome": "COMPLETED", "scenario": "energy-preference"}
```

Self-review command and output:

```text
$ git diff --check
(no output; clean)
```

The working tree was clean after the implementation commit; the report
append is committed separately as the documentation follow-up.
