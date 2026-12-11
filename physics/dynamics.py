"""Angular motion, torque, impulse, and power calculations."""


# Torque

def calculate_external_torque(rocket_inertia: float, initial_angular_acceleration: float) -> float:
    """Estimate external torque from the uncontrolled rocket acceleration."""
    return rocket_inertia * initial_angular_acceleration


def calculate_rocket_net_torque(external_torque: float, motor_torque: float) -> float:
    """Return the net torque on the rocket body after motor reaction torque."""
    return external_torque - motor_torque


# Mechanical power

def calculate_mechanical_power(torque: float, angular_velocity: float) -> float:
    """Return signed rotational power from torque and angular velocity."""
    return torque * angular_velocity
