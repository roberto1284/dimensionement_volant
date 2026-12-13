"""Sample the analytic one-axis solution for the chosen motor profile."""

from math import ceil, isfinite

from physics.dynamics import calculate_external_torque, calculate_rocket_net_torque
from physics.models import ReactionWheel, RollSizing, RollState
from physics.sizing import profile_integral, profile_value


def simulate_roll(sizing: RollSizing, reaction_wheel: ReactionWheel) -> list[RollState]:
    """Calculate rocket and wheel motion from the time-dependent motor torque."""
    if not isfinite(reaction_wheel.J) or reaction_wheel.J <= 0:
        raise ValueError("Wheel inertia must be finite and positive.")
    conditions = sizing.conditions
    duration = conditions.response_time
    external_torque = calculate_external_torque(sizing.J_rocket, conditions)
    times = [step * conditions.dt for step in range(ceil(duration / conditions.dt))
             if step * conditions.dt < duration]
    times.append(duration)
    # Include the exact end of a linear ramp even when it falls between samples.
    if conditions.motor_profile == "linear" and conditions.motor_time < duration:
        times = sorted(set(times + [conditions.motor_time]))
    states: list[RollState] = []
    for time in times:
        impulse = sizing.motor_torque_amplitude * profile_integral(
            time, conditions.motor_profile, conditions.motor_time
        )
        motor_torque = sizing.motor_torque_amplitude * profile_value(
            time, conditions.motor_profile, conditions.motor_time
        )
        # Motor torque acts on the rotor and produces an opposite torque on the body.
        rocket_velocity = conditions.angular_velocity + (external_torque * time - impulse) / sizing.J_rocket
        wheel_absolute_velocity = conditions.angular_velocity + impulse / reaction_wheel.J
        states.append(RollState(
            time=time,
            rocket_angular_velocity=rocket_velocity,
            wheel_relative_angular_velocity=wheel_absolute_velocity - rocket_velocity,
            wheel_absolute_angular_velocity=wheel_absolute_velocity,
            motor_torque=motor_torque,
            external_torque=external_torque,
            rocket_angular_acceleration=calculate_rocket_net_torque(external_torque, motor_torque) / sizing.J_rocket,
        ))
    return states
