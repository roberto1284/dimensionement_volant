"""Angular motion, torque, impulse, and power calculations."""


# Angular velocity

def calculate_rocket_angular_velocity(
    initial_velocity: float,
    time: float,
    response_time: float,
) -> float:
    """Return the rocket velocity during constant deceleration to zero."""
    return initial_velocity * (1 - time / response_time)


def calculate_wheel_absolute_angular_velocity(
    initial_rocket_velocity: float,
    motor_torque: float,
    time: float,
    wheel_inertia: float,
) -> float:
    """Return wheel velocity in the inertial frame during constant torque."""
    return initial_rocket_velocity + motor_torque * time / wheel_inertia


def calculate_wheel_relative_angular_velocity(
    wheel_absolute_velocity: float,
    rocket_velocity: float,
) -> float:
    """Return wheel velocity relative to the rocket body."""
    return wheel_absolute_velocity - rocket_velocity


# Angular acceleration

def calculate_control_angular_acceleration(
    initial_angular_velocity: float,
    response_time: float,
) -> float:
    """Return the constant rocket acceleration needed to stop its roll."""
    return -initial_angular_velocity / response_time


def calculate_wheel_angular_acceleration(motor_torque: float, wheel_inertia: float) -> float:
    """Return the wheel's absolute angular acceleration under motor torque."""
    return motor_torque / wheel_inertia


# Torque

def calculate_external_torque(rocket_inertia: float, initial_angular_acceleration: float) -> float:
    """Estimate external torque from the uncontrolled rocket acceleration."""
    return rocket_inertia * initial_angular_acceleration


def calculate_motor_torque(external_torque: float, rocket_inertia: float, control_acceleration: float) -> float:
    """Return the motor torque applied to the wheel rotor."""
    return external_torque - rocket_inertia * control_acceleration


def calculate_rocket_net_torque(external_torque: float, motor_torque: float) -> float:
    """Return the net torque on the rocket body after motor reaction torque."""
    return external_torque - motor_torque


# Angular impulse

def calculate_angular_impulse(torque: float, duration: float) -> float:
    """Return signed angular impulse for a constant torque and duration."""
    return torque * duration


# Mechanical power

def calculate_mechanical_power(torque: float, angular_velocity: float) -> float:
    """Return signed rotational power from torque and angular velocity."""
    return torque * angular_velocity
