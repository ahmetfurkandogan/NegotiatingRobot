# Negotiating Robot Design

## Intent

Build a simulated warehouse robot that chooses actions by negotiating between competing objectives: safety, delivery time, energy, cost, and human preferences.

The project demonstrates that automation is not blind obedience. The robot should explain which trade-offs it accepted, which alternatives it rejected, and why safety limits cannot be traded away.

## Why This Project

The system combines mechatronics, software architecture, AI planning, optimization, simulation, and human-in-the-loop control. It creates a focused GitHub project with a working demonstration before adding more advanced learning methods.

## Goals

- Simulate one warehouse mobile robot on a grid map.
- Represent robot state, tasks, obstacles, energy, deadlines, and human preferences.
- Generate feasible candidate actions.
- Reject actions that violate hard safety constraints.
- Rank safe actions using negotiable objectives.
- Return an action, decision trace, and explanation.
- Support dynamic obstacles and changing priorities.
- Test safety and decision invariants independently from the simulator.

## Non-goals

- Physical robot control in the first release.
- Real-time motion planning for continuous 3D environments.
- Training a reinforcement-learning policy in the MVP.
- Multiple robots in the MVP.
- Natural-language control as the primary interface.
- Pretending that an optimizer provides proof of real-world safety.

## Anti-goals

- A black-box model that cannot explain a decision.
- A system that trades safety for speed or delivery success.
- A large framework with unused abstraction layers.
- A dashboard that hides the decision engine's behavior.

## Constraints

- Safety constraints are hard constraints.
- Time, energy, cost, and preference are soft objectives.
- Every selected action must have a reproducible decision trace.
- Every rejected candidate must include a rejection reason.
- The simulator must be deterministic when given the same seed and inputs.
- Planner logic must run without a graphical interface.
- The first demo must use one robot, one map, and one task at a time.

## Approaches Considered

### Centralized constrained planner

One planner owns candidate generation, constraint validation, objective scoring, and action selection.

This is the chosen MVP architecture. It gives the clearest ownership, simplest testing, and strongest safety boundary.

### Multi-agent negotiation

Separate agents represent safety, energy, delivery, cost, and human preference. A protocol selects a final action.

This is a later extension. It adds expressive negotiation behavior but makes correctness, latency, and debugging harder before the core domain is proven.

### Hierarchical learning planner

A learned policy chooses high-level goals while a deterministic planner selects safe actions.

This is a later extension. It can demonstrate learning, but it requires training data and simulation quality that the MVP does not yet have.

### Selected direction

Use a centralized constrained planner first. Keep decision interfaces narrow enough that a later negotiation layer or learned policy can propose preferences and candidate goals without owning safety validation.

## System Architecture

```text
Scenario / Human Preference
            |
            v
       World State
            |
            v
   Candidate Action Generator
            |
            v
      Safety Constraint Gate
            |
       safe candidates
            v
       Objective Scorer
            |
            v
       Decision Selector
            |
            +----> Decision Trace and Explanation
            |
            v
       Simulator Transition
            |
            v
        New World State
```

### Components

#### World model

Owns the map, robot state, task state, obstacles, energy, time, and simulation clock. It exposes immutable state snapshots and applies only validated actions.

#### Candidate action generator

Produces bounded actions such as move north, move south, move east, move west, wait, or deliver. It does not decide whether an action is safe.

#### Safety constraint gate

Evaluates hard constraints. It rejects collisions, blocked-cell entry, invalid delivery, impossible battery usage, and actions outside the map.

The gate is the trust boundary. No soft objective can override it.

#### Objective scorer

Scores safe candidates using weighted objectives: delivery progress, time, energy, cost, and human preference. It must expose per-objective contributions.

#### Decision selector

Chooses the highest-scoring safe action using deterministic tie-breaking. It returns the selected action and all candidate evaluations.

#### Explanation builder

Converts the decision trace into structured facts. A later natural-language layer may render these facts, but it must not invent reasons.

#### Simulator

Applies the selected action, advances time, updates energy, moves dynamic obstacles, and emits the next immutable world state.

#### Scenario runner

Loads deterministic scenarios and runs repeated decision steps. It supports demonstrations, regression tests, and benchmark output.

## Core Domain Model

The MVP needs these concepts:

- `Position`: integer grid coordinates.
- `Action`: one bounded robot action.
- `RobotState`: position, battery, load state, and status.
- `Task`: pickup or delivery target, deadline, and completion state.
- `Obstacle`: static or dynamic blocked position.
- `WorldState`: complete immutable snapshot at one simulation step.
- `HardConstraintResult`: pass or rejection with a reason code.
- `ObjectiveWeights`: normalized weights for soft objectives.
- `CandidateEvaluation`: action, safety result, objective scores, and total score.
- `Decision`: selected action plus complete trace.
- `Scenario`: initial state, task, obstacles, preferences, and random seed.

## Decision Invariants

1. The planner never selects an action that fails a hard safety constraint.
2. The simulator never applies an invalid action.
3. Every decision has exactly one selected action unless no safe action exists.
4. Every rejected candidate has at least one stable reason code.
5. Same input state, preferences, and seed produce the same decision.
6. Changing a soft preference cannot make an unsafe action selectable.
7. Tie-breaking is deterministic and documented.
8. An empty safe-action set produces an explicit blocked state, not a fabricated action.
9. Explanations are derived from the decision trace.
10. Energy never increases during simulation.

## Negotiation Semantics

The MVP treats negotiation as preference trade-off, not safety bargaining.

Hard constraints:

- No collision.
- No blocked-cell entry.
- No out-of-map movement.
- Enough energy for the action plus configured reserve.
- Valid task transition.

Soft objectives:

- Reduce delivery delay.
- Reduce energy use.
- Reduce movement cost.
- Follow human priority weights.

The human can change soft weights and task priority. The human cannot disable hard constraints through preferences.

## Failure Behavior

- If safe actions exist, select the best deterministic candidate.
- If no safe action exists, return `BLOCKED` with constraint reasons.
- If the task is complete, return `COMPLETED` without moving.
- If input state is invalid, reject the planning request before candidate generation.
- If the simulator receives an invalid action, fail closed and preserve the previous state.

## MVP Demonstration

The first demonstration should show three scenarios:

1. The shortest route is safe and selected.
2. A shorter route becomes blocked, so the robot chooses a slower safe route.
3. Human energy preference changes the selected safe route, while unsafe routes remain rejected.

Example output:

```text
Selected action: MOVE_EAST
Reason: safe route with lowest weighted objective cost
Rejected alternatives:
- MOVE_NORTH: blocked cell
- MOVE_SOUTH: outside map
Trade-off:
- delivery progress: +0.8
- energy cost: -0.2
- human energy preference: +0.1
```

## Proposed Technology

Use Python for the MVP because it supports simulation, optimization, testing, and later ML work with low setup cost.

Proposed initial stack:

- Python 3.12+
- `pytest` for unit and invariant tests
- Standard library data classes and enums for core domain types
- A lightweight grid simulator owned by the project
- Optional optimizer dependency only after a scoring baseline is tested
- CLI output before adding a web dashboard

The first implementation should avoid a database, message broker, web service, and robotics middleware. Add them only when a concrete requirement appears.

## Delivery Stages

1. Domain model and deterministic grid world.
2. Candidate generation and hard safety gate.
3. Objective scoring and deterministic selection.
4. Decision traces and explanations.
5. Scenario runner and CLI demonstrations.
6. Property and invariant tests.
7. Human preference negotiation.
8. Optional multi-agent or reinforcement-learning extension.

## Success Criteria

The MVP succeeds when a new developer can run three scenarios and observe:

- The robot completes a safe delivery.
- The robot avoids a blocked shortcut.
- Preference changes alter safe choices.
- Unsafe choices remain impossible.
- Each decision is explainable from structured trace data.
- Tests prove the core invariants.

## Builder Review Resolutions

The builder review identified six questions. These calls keep the MVP concrete without changing the selected architecture.

- Use the proposed defaults: warehouse grid world, Python 3.12+, CLI-first interaction, one robot, one task, and centralized planning.
- Model one task as pickup followed by delivery. This gives the robot a meaningful task state without adding multiple-task scheduling.
- Plan one bounded action per decision cycle. Replan from the new world snapshot after every action.
- Move dynamic obstacles deterministically after the robot action and before the next planning cycle. This keeps the current decision based on a stable snapshot.
- Keep the simulation in `BLOCKED` state when no safe action exists. The scenario runner may stop and report it; it must not fabricate an action.
- Apply human energy preference to action and route objective scoring. It changes safe route selection, not hard constraints or task validity.

## Remaining Approval

Approve the design and the builder-review resolutions above before implementation planning. Changes after approval that affect task semantics, timing, or safety rules require a design update.
