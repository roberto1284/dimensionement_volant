"""Generate time samples for the ideal constant-torque roll model."""

from math import ceil, isclose, isfinite

from physics.dynamics import (
    calculate_rocket_angular_velocity,
    calculate_wheel_absolute_angular_velocity,
    calculate_wheel_relative_angular_velocity,
)
from physics.models import ReactionWheel, RollSizing, RollState


def simulate_roll(sizing: RollSizing, reaction_wheel: ReactionWheel) -> list[RollState]:
    """Sample the exact constant-torque solution at the requested time step."""
    if not isfinite(reaction_wheel.J) or reaction_wheel.J <= 0:
        raise ValueError("Wheel inertia must be finite and positive.")

    angular_velocity = sizing.conditions.angular_velocity
    response_time = sizing.conditions.response_time
    dt = sizing.conditions.dt
    final_wheel_velocity = angular_velocity + sizing.angular_impulse / reaction_wheel.J
    if abs(final_wheel_velocity) > sizing.max_wheel_angular_velocity and not isclose(
        abs(final_wheel_velocity),
        sizing.max_wheel_angular_velocity,
        rel_tol=1e-12,
    ):
        raise ValueError("Wheel inertia is insufficient for the specified speed limit.")

    times = [step * dt for step in range(ceil(response_time / dt)) if step * dt < response_time]
    times.append(response_time)
    states: list[RollState] = []
    for time in times:
        rocket_velocity = calculate_rocket_angular_velocity(
            angular_velocity,
            time,
            response_time,
        )
        wheel_absolute_velocity = calculate_wheel_absolute_angular_velocity(
            angular_velocity,
            sizing.motor_torque,
            time,
            reaction_wheel.J,
        )
        wheel_relative_velocity = calculate_wheel_relative_angular_velocity(
            wheel_absolute_velocity,
            rocket_velocity,
        )
        states.append(
            RollState(
                time=time,
                rocket_angular_velocity=rocket_velocity,
                wheel_relative_angular_velocity=wheel_relative_velocity,
                wheel_absolute_angular_velocity=wheel_absolute_velocity,
            )
        )
    return states
