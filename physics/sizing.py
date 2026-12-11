"""Calculate the motor torque profile needed to stop rocket roll."""

from math import expm1, isfinite

from physics.models import RollConditions, RollSizing, Rocket
from physics.dynamics import calculate_external_torque


def profile_value(time: float, profile: str, motor_time: float) -> float:
    """Return the normalized motor torque at a given time."""
    if profile == "linear":
        return min(time / motor_time, 1.0)
    return -expm1(-time / motor_time)


def profile_integral(time: float, profile: str, motor_time: float) -> float:
    """Return the time integral of the normalized motor torque."""
    if profile == "linear":
        if time <= motor_time:
            return time * (time / motor_time) / 2
        return time - motor_time / 2
    ratio = time / motor_time
    if ratio < 1e-4:
        # Avoid cancellation when the exponential response is still near zero.
        return time * ratio * (0.5 - ratio / 6 + ratio * ratio / 24)
    return time + motor_time * expm1(-ratio)


def calculate_roll_sizing(rocket: Rocket, conditions: RollConditions) -> RollSizing:
    """Choose the profile amplitude that stops the rocket at the response time."""
    if not isfinite(rocket.J) or rocket.J <= 0:
        raise ValueError("Rocket roll inertia must be finite and positive.")
    external_torque = calculate_external_torque(rocket.J, conditions.angular_acceleration)
    duration = conditions.response_time
    integral = profile_integral(duration, conditions.motor_profile, conditions.motor_time)
    if not isfinite(integral) or integral <= 0:
        raise ValueError("Motor response profile cannot be evaluated for these inputs.")
    # The motor impulse must cancel the initial rocket momentum and external impulse.
    amplitude = (rocket.J * conditions.angular_velocity + external_torque * duration) / integral
    peak = abs(amplitude * profile_value(duration, conditions.motor_profile, conditions.motor_time))
    if not isfinite(amplitude) or not isfinite(peak):
        raise ValueError("Motor torque is outside the numerical range.")
    return RollSizing(
        J_rocket=rocket.J,
        conditions=conditions,
        external_torque=external_torque,
        motor_torque_amplitude=amplitude,
        maximum_motor_torque=peak,
    )
