# Negotiating Robot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a deterministic warehouse-grid robot that selects safe actions by balancing delivery progress, time, energy, cost, and human preferences.

**Architecture:** Use a centralized, one-step constrained planner. Immutable world state flows through candidate generation, hard safety validation, soft-objective scoring, deterministic selection, trace generation, and simulator transition. Keep safety validation independent from scoring so preferences can never enable unsafe behavior.

**Tech Stack:** Python 3.12+, standard-library dataclasses/enums, `pytest`, CLI entry point, no database or web service in MVP.

**Spec:** `docs/superpowers/specs/2026-11-28-negotiating-robot-design.md`

## Global Constraints

- Safety constraints are hard constraints.
- Time, energy, cost, and preference are soft objectives.
- Every selected action has a reproducible decision trace.
- Every rejected candidate has a stable reason code.
- Same state, preferences, and seed produce the same decision.
- The MVP uses one robot and one pickup-delivery task.
- The planner selects one bounded action per cycle and replans after each transition.
- Dynamic obstacles move deterministically after the robot action and before the next planning cycle.
- If no safe action exists, the simulator remains in `BLOCKED` state.
- Explanations derive from structured trace data.

## Review Focus

- Unsafe action with a favorable score: safety gate must reject it before scoring can select it. Test in Task 2.
- No safe action: planner must return `BLOCKED` without fabricating an action. Test in Task 3.
- Equal scores: selector must use documented deterministic tie-breaking. Test in Task 3.
- Invalid simulator action: simulator must preserve the previous state. Test in Task 4.
- Repeated seed and state: scenario run must produce identical decisions. Test in Task 5.

---

### Task 1: Project Bootstrap and Domain Model

**Files:**
- Create: `pyproject.toml`
- Create: `src/negotiating_robot/__init__.py`
- Create: `src/negotiating_robot/domain.py`
- Create: `tests/unit/test_domain.py`

**Interfaces:**
- Produces immutable domain types: `Position`, `Action`, `RobotState`, `Task`, `Obstacle`, `WorldState`, `ObjectiveWeights`, `PlannerStatus`, and `Scenario`.
- Produces `WorldState.validate() -> tuple[str, ...]` for structural input validation.

- [ ] **Step 1: Write failing domain tests**

  Test position movement, action enumeration, pickup/delivery task states, immutable world snapshots, and invalid negative battery.

- [ ] **Step 2: Run tests to verify they fail**

  Run: `pytest tests/unit/test_domain.py -q`

  Expected: FAIL because the package and domain types do not exist.

- [ ] **Step 3: Implement the domain types**

  Use frozen dataclasses for state values, enums for bounded states and reason-safe names, and tuples/frozensets for collection fields. Keep domain types free of simulator and planner logic.

- [ ] **Step 4: Run tests to verify they pass**

  Run: `pytest tests/unit/test_domain.py -q`

  Expected: PASS.

- [ ] **Step 5: Commit**

  ```bash
  git add pyproject.toml src/negotiating_robot/__init__.py src/negotiating_robot/domain.py tests/unit/test_domain.py
  git commit -m "feat: add negotiating robot domain model"
  ```

### Task 2: Candidate Generation and Safety Gate

**Files:**
- Create: `src/negotiating_robot/constraints.py`
- Create: `tests/unit/test_constraints.py`

**Interfaces:**
- Consumes: `WorldState`, `Action`, `Position` from `domain.py`.
- Produces: `generate_candidates(state: WorldState) -> tuple[Action, ...]`.
- Produces: `validate_action(state: WorldState, action: Action) -> HardConstraintResult`.
- Produces stable reason codes: `OUT_OF_BOUNDS`, `BLOCKED_CELL`, `COLLISION`, `INSUFFICIENT_ENERGY`, `INVALID_TASK_TRANSITION`, and `SAFE`.

- [ ] **Step 1: Write failing safety tests**

  Assert candidates are bounded and deterministic. Assert blocked cells, map edges, insufficient energy, invalid delivery, and collisions are rejected. Assert an unsafe action remains rejected even when its objective value would be best.

- [ ] **Step 2: Run tests to verify they fail**

  Run: `pytest tests/unit/test_constraints.py -q`

  Expected: FAIL because candidate generation and validation do not exist.

- [ ] **Step 3: Implement candidate generation and validation**

  Generate movement, wait, pickup, and deliver actions in documented enum order. Validate hard constraints only. Do not calculate soft objective scores in this module.

- [ ] **Step 4: Run tests to verify they pass**

  Run: `pytest tests/unit/test_constraints.py -q`

  Expected: PASS.

- [ ] **Step 5: Commit**

  ```bash
  git add src/negotiating_robot/constraints.py tests/unit/test_constraints.py
  git commit -m "feat: add bounded actions and safety gate"
  ```

### Task 3: Objective Scoring and Decision Selection

**Files:**
- Create: `src/negotiating_robot/planner.py`
- Create: `tests/unit/test_planner.py`

**Interfaces:**
- Consumes: domain types from `domain.py`; `generate_candidates` and `validate_action` from `constraints.py`.
- Produces: `score_action(state: WorldState, action: Action, weights: ObjectiveWeights) -> CandidateEvaluation`.
- Produces: `plan(state: WorldState, weights: ObjectiveWeights) -> Decision`.
- `Decision` contains `status`, optional `selected_action`, all candidate evaluations, and structured explanation facts.

- [ ] **Step 1: Write failing planner tests**

  Assert safe actions receive per-objective contributions. Assert human energy preference changes selection among safe routes. Assert unsafe actions never enter the selectable set. Assert no safe action returns `BLOCKED` with no selected action. Assert equal scores use documented enum-order tie-breaking.

- [ ] **Step 2: Run tests to verify they fail**

  Run: `pytest tests/unit/test_planner.py -q`

  Expected: FAIL because scoring and planning do not exist.

- [ ] **Step 3: Implement scoring and planning**

  Validate first, score only safe candidates, normalize objective contributions, sum weighted values, and select the highest score. Keep tie-breaking deterministic. Return structured facts instead of generated prose.

- [ ] **Step 4: Run tests to verify they pass**

  Run: `pytest tests/unit/test_planner.py -q`

  Expected: PASS.

- [ ] **Step 5: Commit**

  ```bash
  git add src/negotiating_robot/planner.py tests/unit/test_planner.py
  git commit -m "feat: add preference-aware constrained planner"
  ```

### Task 4: Simulator Transition and Dynamic Obstacles

**Files:**
- Create: `src/negotiating_robot/simulator.py`
- Create: `tests/unit/test_simulator.py`

**Interfaces:**
- Consumes: `WorldState`, `Action`, `PlannerStatus` from `domain.py`; `validate_action` from `constraints.py`.
- Produces: `apply_action(state: WorldState, action: Action) -> WorldState`.
- Produces: `advance_dynamic_obstacles(state: WorldState) -> WorldState`.
- Produces: `run_cycle(state: WorldState, weights: ObjectiveWeights) -> CycleResult`.

- [ ] **Step 1: Write failing simulator tests**

  Assert valid movement updates position, time, and energy. Assert pickup and delivery update task state. Assert dynamic obstacles move deterministically after the robot action. Assert invalid actions preserve the exact previous state. Assert completed and blocked states do not move.

- [ ] **Step 2: Run tests to verify they fail**

  Run: `pytest tests/unit/test_simulator.py -q`

  Expected: FAIL because simulator transitions do not exist.

- [ ] **Step 3: Implement fail-closed transitions**

  Revalidate actions at the simulator boundary. Apply the robot action first, then move dynamic obstacles using the scenario seed and step index. Preserve state on invalid actions and represent blocked/completed outcomes explicitly.

- [ ] **Step 4: Run tests to verify they pass**

  Run: `pytest tests/unit/test_simulator.py -q`

  Expected: PASS.

- [ ] **Step 5: Commit**

  ```bash
  git add src/negotiating_robot/simulator.py tests/unit/test_simulator.py
  git commit -m "feat: add deterministic warehouse simulation"
  ```

### Task 5: Scenarios, Reproducibility, and CLI Demonstration

**Files:**
- Create: `src/negotiating_robot/scenarios.py`
- Create: `src/negotiating_robot/cli.py`
- Modify: `pyproject.toml`
- Create: `tests/integration/test_scenarios.py`

**Interfaces:**
- Consumes: domain, planner, and simulator interfaces from Tasks 1–4.
- Produces: `build_demo_scenarios() -> tuple[Scenario, ...]`.
- Produces: `run_scenario(scenario: Scenario) -> ScenarioResult`.
- Produces CLI command: `python -m negotiating_robot.cli --scenario <name>`.

- [ ] **Step 1: Write failing integration tests**

  Define three scenarios: safe shortest route, blocked shortcut with safe detour, and human energy preference changing a safe route. Assert completion or blocked status, decision traces, and reproducibility across two identical runs.

- [ ] **Step 2: Run tests to verify they fail**

  Run: `pytest tests/integration/test_scenarios.py -q`

  Expected: FAIL because scenario construction and execution do not exist.

- [ ] **Step 3: Implement scenarios and CLI**

  Keep scenario definitions deterministic and small. Print selected action, status, rejected reason codes, objective contributions, and final outcome. Add a console script entry point only if it does not duplicate the module command.

- [ ] **Step 4: Run tests and manual demonstrations**

  Run: `pytest -q`

  Expected: PASS.

  Run: `python -m negotiating_robot.cli --scenario blocked-shortcut`

  Expected: output shows the unsafe shortcut rejection and selected safe detour.

- [ ] **Step 5: Commit**

  ```bash
  git add pyproject.toml src/negotiating_robot/scenarios.py src/negotiating_robot/cli.py tests/integration/test_scenarios.py
  git commit -m "feat: add reproducible scenarios and CLI demo"
  ```

### Task 6: Invariant and Property Coverage

**Files:**
- Modify: `tests/unit/test_constraints.py`
- Modify: `tests/unit/test_planner.py`
- Modify: `tests/unit/test_simulator.py`
- Modify: `tests/integration/test_scenarios.py`

**Interfaces:**
- Consumes: completed planner and simulator behavior from Tasks 1–5.
- Produces: regression coverage for safety, determinism, state preservation, energy monotonicity, and explanation trace completeness.

- [ ] **Step 1: Add invariant tests**

  Assert unsafe actions are never selected, energy never increases, invalid transitions preserve state, every rejected candidate has a reason code, every selected action has trace data, and repeated seeded runs match.

- [ ] **Step 2: Run the full test suite**

  Run: `pytest -q`

  Expected: PASS with all MVP tests green.

- [ ] **Step 3: Run the three demo scenarios**

  Run: `python -m negotiating_robot.cli --scenario safe-shortest`, `python -m negotiating_robot.cli --scenario blocked-shortcut`, and `python -m negotiating_robot.cli --scenario energy-preference`.

  Expected: each output demonstrates the corresponding design requirement.

- [ ] **Step 4: Commit**

  ```bash
  git add tests
  git commit -m "test: prove negotiating robot invariants"
  ```

## Self-Review

- Spec coverage: intent, goals, non-goals, anti-goals, constraints, domain model, safety boundary, negotiation semantics, failure behavior, demos, technology, delivery stages, and success criteria map to Tasks 1–6.
- Step scan: each task has a failing test, focused implementation, verification, and commit.
- Type consistency: later tasks consume only interfaces produced by earlier tasks.
- Review focus: all five failure modes have explicit tests in the owning tasks.
- Proportion: the plan defines files, interfaces, tests, and exact behavior without prescribing implementation bodies.
