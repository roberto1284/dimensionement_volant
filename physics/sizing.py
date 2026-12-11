"""Coordinate the physical calculations for roll sizing."""

from math import isfinite

from physics.dynamics import (
    calculate_angular_impulse,
    calculate_control_angular_acceleration,
    calculate_external_torque,
    calculate_motor_torque,
)
from physics.models import RollConditions, RollSizing, Rocket


def calculate_minimum_wheel_inertia(
    angular_impulse: float,
    max_relative_angular_velocity: float,
    initial_rocket_angular_velocity: float,
) -> float:
    """Return the minimum wheel inertia that respects the relative-speed limit."""
    if max_relative_angular_velocity <= abs(initial_rocket_angular_velocity):
        raise ValueError("V1 requires the wheel speed limit to exceed the initial rocket speed.")
    if angular_impulse == 0:
        return 0.0
    direction = 1.0 if angular_impulse > 0 else -1.0
    denominator = max_relative_angular_velocity - direction * initial_rocket_angular_velocity
    if denominator <= 0:
        raise ValueError("Wheel speed limit leaves no positive sizing solution.")
    return abs(angular_impulse) / denominator


def calculate_roll_sizing(
    rocket: Rocket,
    conditions: RollConditions,
    max_wheel_angular_velocity: float,
) -> RollSizing:
    """Calculate ideal constant-torque roll-control requirements."""
    if not isfinite(rocket.J) or rocket.J <= 0:
        raise ValueError("Rocket roll inertia must be finite and positive.")
    if not isfinite(max_wheel_angular_velocity) or max_wheel_angular_velocity <= 0:
        raise ValueError("Maximum wheel velocity must be finite and positive.")

    external_torque = calculate_external_torque(
        rocket.J,
        conditions.angular_acceleration,
    )
    control_acceleration = calculate_control_angular_acceleration(
        conditions.angular_velocity,
        conditions.response_time,
    )
    motor_torque = calculate_motor_torque(external_torque, rocket.J, control_acceleration)
    impulse = calculate_angular_impulse(motor_torque, conditions.response_time)
    minimum_inertia = calculate_minimum_wheel_inertia(
        impulse,
        max_wheel_angular_velocity,
        conditions.angular_velocity,
    )
    return RollSizing(
        J_rocket=rocket.J,
        conditions=conditions,
        max_wheel_angular_velocity=max_wheel_angular_velocity,
        external_torque=external_torque,
        motor_torque=motor_torque,
        control_angular_acceleration=control_acceleration,
        angular_impulse=impulse,
        minimum_J=minimum_inertia,
    )
