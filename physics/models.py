"""Data models shared by the physics calculation modules."""

from dataclasses import dataclass
from math import isfinite
from typing import Literal


RocketMaterial = Literal["Alu", "carbon_fiber"]
WheelModel = Literal["solid_disk"]


@dataclass
class Rocket:
    mass: float             # [kg]
    J: float                # [kg·m²] - excludes the reaction wheel rotor
    center_of_mass: float   # [m]


@dataclass
class RollConditions:
    angular_velocity: float       # [rad/s] - initial rocket velocity
    angular_acceleration: float   # [rad/s²] - rocket before control
    response_time: float          # [s]
    dt: float                     # [s]

    def __post_init__(self) -> None:
        if not isfinite(self.angular_velocity):
            raise ValueError("Angular velocity must be finite.")
        if not isfinite(self.angular_acceleration):
            raise ValueError("Angular acceleration must be finite.")
        if not isfinite(self.response_time) or self.response_time <= 0:
            raise ValueError("Response time must be finite and positive.")
        if not isfinite(self.dt) or self.dt <= 0:
            raise ValueError("Time step must be finite and positive.")


@dataclass
class ReactionWheel:
    model: WheelModel
    density: float          # [kg/m³]
    diameter: float         # [m]
    height: float            # [m]
    mass: float              # [kg]
    J: float                 # [kg·m²]


@dataclass
class RollState:
    time: float                              # [s]
    rocket_angular_velocity: float           # [rad/s]
    wheel_relative_angular_velocity: float   # [rad/s]
    wheel_absolute_angular_velocity: float   # [rad/s]


@dataclass
class RollSizing:
    J_rocket: float                       # [kg·m²]
    conditions: RollConditions
    max_wheel_angular_velocity: float     # [rad/s] - relative to rocket
    external_torque: float                # [N·m] - signed
    motor_torque: float                   # [N·m] - signed torque on rotor
    control_angular_acceleration: float   # [rad/s²]
    angular_impulse: float                # [N·m·s] - signed
    minimum_J: float                      # [kg·m²]
