"""Angular motion, torque, impulse, and power calculations."""

from physics.models import RollConditions


def calculate_external_torque(rocket_inertia: float, conditions: RollConditions) -> float:
    """Return the signed external torque for the selected model."""
    if conditions.external_model == "constant":
        return rocket_inertia * conditions.angular_acceleration
    return 0.0


def calculate_rocket_net_torque(external_torque: float, motor_torque: float) -> float:
    """Return the net torque on the rocket body after motor reaction torque."""
    return external_torque - motor_torque


def calculate_mechanical_power(torque: float, angular_velocity: float) -> float:
    """Return signed rotational power from torque and angular velocity."""
    return torque * angular_velocity
