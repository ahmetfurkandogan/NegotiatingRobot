from dataclasses import replace

from negotiating_robot.domain import (
    Action,
    LoadState,
    Obstacle,
    ObstacleKind,
    ObjectiveWeights,
    PlannerStatus,
    Position,
    RobotState,
    RobotStatus,
    Scenario,
    Task,
    TaskState,
    WorldState,
)
from negotiating_robot.simulator import (
    advance_dynamic_obstacles,
    apply_action,
    run_cycle,
)
from negotiating_robot import planner as planner_module


def make_state(**changes: object) -> WorldState:
    state = WorldState(
        width=5,
        height=5,
        robot=RobotState(position=Position(1, 1), battery=5),
        task=Task(pickup=Position(1, 1), delivery=Position(3, 3)),
        obstacles=frozenset({
            Obstacle(Position(2, 2), ObstacleKind.DYNAMIC),
            Obstacle(Position(4, 4), ObstacleKind.STATIC),
        }),
    )
    return replace(state, **changes)


def test_valid_movement_updates_position_time_step_and_energy() -> None:
    state = make_state()

    next_state = apply_action(state, Action.MOVE_EAST)

    assert next_state.robot.position == Position(2, 1)
    assert next_state.robot.battery == 3.5
    assert next_state.robot.status is RobotStatus.MOVING
    assert next_state.time == 1
    assert next_state.step == 1


def test_pickup_and_delivery_update_task_and_load_state() -> None:
    picked = apply_action(make_state(), Action.PICKUP)
    assert picked.task.state is TaskState.PICKED_UP
    assert picked.robot.load is LoadState.LOADED
    assert picked.time == 1

    delivered = apply_action(
        replace(
            picked,
            robot=replace(picked.robot, position=Position(3, 3)),
        ),
        Action.DELIVER,
    )
    assert delivered.task.state is TaskState.DELIVERED
    assert delivered.robot.load is LoadState.EMPTY
    assert delivered.status is PlannerStatus.COMPLETED


def test_dynamic_obstacles_advance_deterministically_after_robot_action() -> None:
    state = make_state(seed=1)
    moved = advance_dynamic_obstacles(apply_action(state, Action.WAIT))

    assert moved.obstacles == frozenset({
        Obstacle(Position(2, 3), ObstacleKind.DYNAMIC),
        Obstacle(Position(4, 4), ObstacleKind.STATIC),
    })
    assert moved.obstacles == advance_dynamic_obstacles(apply_action(state, Action.WAIT)).obstacles
    different_seed = advance_dynamic_obstacles(
        apply_action(replace(state, seed=999), Action.WAIT)
    )
    assert different_seed.obstacles == frozenset({
        Obstacle(Position(2, 1), ObstacleKind.DYNAMIC),
        Obstacle(Position(4, 4), ObstacleKind.STATIC),
    })
    assert different_seed.obstacles != moved.obstacles
    assert any(obstacle.kind is ObstacleKind.STATIC and obstacle.position == Position(4, 4)
               for obstacle in moved.obstacles)


def test_crowded_dynamic_obstacles_keep_distinct_destinations() -> None:
    state = WorldState(
        width=3,
        height=3,
        robot=RobotState(position=Position(0, 0), battery=20),
        task=Task(Position(0, 2), Position(1, 2)),
        seed=0,
        obstacles=frozenset(
            {
                Obstacle(Position(0, 1), ObstacleKind.DYNAMIC),
                Obstacle(Position(1, 1), ObstacleKind.DYNAMIC),
                Obstacle(Position(2, 1), ObstacleKind.DYNAMIC),
                Obstacle(Position(1, 0), ObstacleKind.STATIC),
                Obstacle(Position(2, 0), ObstacleKind.STATIC),
                Obstacle(Position(2, 2), ObstacleKind.STATIC),
            }
        ),
    )

    moved = advance_dynamic_obstacles(state)
    dynamic_positions = {
        obstacle.position for obstacle in moved.obstacles if obstacle.is_dynamic
    }

    assert len(dynamic_positions) == 3
    assert dynamic_positions == {Position(0, 2), Position(1, 2), Position(1, 1)}


def test_scenario_seed_propagates_to_initial_state_and_obstacle_transition() -> None:
    base_state = make_state()
    first = Scenario("first", base_state, seed=1)
    second = Scenario("second", base_state, seed=999)

    assert first.initial_state.seed == 1
    assert second.initial_state.seed == 999
    first_next = advance_dynamic_obstacles(
        apply_action(first.initial_state, Action.WAIT)
    )
    second_next = advance_dynamic_obstacles(
        apply_action(second.initial_state, Action.WAIT)
    )
    assert first_next.obstacles == frozenset({
        Obstacle(Position(2, 3), ObstacleKind.DYNAMIC),
        Obstacle(Position(4, 4), ObstacleKind.STATIC),
    })
    assert second_next.obstacles == frozenset({
        Obstacle(Position(2, 1), ObstacleKind.DYNAMIC),
        Obstacle(Position(4, 4), ObstacleKind.STATIC),
    })
    assert first_next.obstacles != second_next.obstacles


def test_invalid_action_preserves_exact_previous_state() -> None:
    state = make_state(
        robot=RobotState(position=Position(0, 0), battery=5),
    )

    result = apply_action(state, Action.MOVE_NORTH)

    assert result is state


def test_invalid_transitions_preserve_the_exact_previous_state() -> None:
    cases = (
        (
            make_state(robot=RobotState(position=Position(0, 0), battery=5)),
            Action.MOVE_NORTH,
        ),
        (make_state(), Action.DELIVER),
        (
            make_state(
                robot=RobotState(position=Position(1, 1), battery=2),
                battery_reserve=2,
            ),
            Action.MOVE_EAST,
        ),
        (
            make_state(robot=RobotState(position=Position(0, 0), battery=5)),
            Action.PICKUP,
        ),
    )

    for state, action in cases:
        assert apply_action(state, action) is state


def test_valid_actions_never_increase_energy() -> None:
    state = make_state()

    for action in Action:
        next_state = apply_action(state, action)
        assert next_state.robot.battery <= state.robot.battery


def test_energy_is_monotonic_across_repeated_cycles() -> None:
    state = make_state(
        task=Task(Position(0, 0), Position(4, 4)),
        robot=RobotState(Position(1, 1), battery=20),
    )
    previous_battery = state.robot.battery

    for _ in range(12):
        result = run_cycle(state, ObjectiveWeights())
        assert result.state.robot.battery <= previous_battery
        previous_battery = result.state.robot.battery
        state = result.state
        if state.status is not PlannerStatus.READY:
            break


def test_completed_and_blocked_states_do_not_move() -> None:
    completed = make_state(
        status=PlannerStatus.COMPLETED,
        task=Task(Position(1, 1), Position(3, 3), TaskState.DELIVERED),
    )
    blocked = make_state(status=PlannerStatus.BLOCKED)

    assert apply_action(completed, Action.WAIT) is completed
    assert advance_dynamic_obstacles(completed) is completed
    assert run_cycle(blocked, ObjectiveWeights()).state is blocked

    completed_result = run_cycle(
        replace(completed, status=PlannerStatus.READY), ObjectiveWeights()
    )
    assert completed_result.state.status is PlannerStatus.COMPLETED
    assert completed_result.state.time == completed.time


def test_run_cycle_marks_valid_state_blocked_when_all_candidates_are_unsafe(
    monkeypatch,
) -> None:
    state = make_state(robot=RobotState(position=Position(0, 0), battery=5))
    assert state.validate() == ()
    monkeypatch.setattr(
        planner_module,
        "generate_candidates",
        lambda _: (Action.MOVE_NORTH,),
    )

    result = run_cycle(state, ObjectiveWeights())

    assert result.decision.status is PlannerStatus.BLOCKED
    assert result.decision.selected_action is None
    assert result.state.status is PlannerStatus.BLOCKED
    assert result.state.robot.status is RobotStatus.BLOCKED
    assert result.state.robot.position == state.robot.position
    assert result.state.robot.battery == state.robot.battery
    assert result.state.time == state.time
    assert result.state.step == state.step


def test_run_cycle_applies_planned_action_then_obstacle_transition() -> None:
    state = make_state(
        task=Task(Position(0, 0), Position(4, 4)),
        robot=RobotState(Position(1, 1), battery=5),
    )

    result = run_cycle(state, ObjectiveWeights())

    assert result.decision.status is PlannerStatus.READY
    assert result.state.time == 1
    assert result.state.step == 1
    assert result.state.robot.position != state.robot.position
