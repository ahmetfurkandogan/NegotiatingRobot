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
