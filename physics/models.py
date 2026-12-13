"""Data models shared by the physics calculation modules."""

from dataclasses import dataclass
from math import isfinite
from typing import Literal


RocketMaterial = Literal["Alu", "carbon_fiber"]
WheelModel = Literal["solid_disk", "annulus"]
ExternalTorqueModel = Literal["none", "constant"]


@dataclass
class Rocket:
    mass: float             # [kg]
    J: float                # [kg·m²] - excludes the reaction wheel rotor
    center_of_mass: float   # [m]


@dataclass
class RollConditions:
    angular_velocity: float       # [rad/s] - initial rocket velocity
    angular_acceleration: float   # [rad/s²] - used for constant external torque
    response_time: float          # [s]
    dt: float                     # [s]
    motor_profile: Literal["linear", "exponential"]
    motor_time: float             # [s] - ramp duration or exponential time constant
    external_model: ExternalTorqueModel = "constant"

    def __post_init__(self) -> None:
        if not isfinite(self.angular_velocity):
            raise ValueError("Angular velocity must be finite.")
        if not isfinite(self.angular_acceleration):
            raise ValueError("Angular acceleration must be finite.")
        if self.external_model not in ("none", "constant"):
            raise ValueError("Unsupported external torque model.")
        if not isfinite(self.response_time) or self.response_time <= 0:
            raise ValueError("Response time must be finite and positive.")
        if not isfinite(self.dt) or self.dt <= 0:
            raise ValueError("Time step must be finite and positive.")
        if self.motor_profile not in ("linear", "exponential"):
            raise ValueError("Unsupported motor profile.")
        if not isfinite(self.motor_time) or self.motor_time <= 0:
            raise ValueError("Motor response time must be finite and positive.")


@dataclass
class ReactionWheel:
    model: WheelModel
    density: float          # [kg/m³]
    diameter: float         # [m]
    height: float            # [m]
    mass: float              # [kg]
    J: float                 # [kg·m²]
    inner_radius: float = 0.0  # [m] - zero for a solid disk


@dataclass
class RollState:
    time: float                              # [s]
    rocket_angular_velocity: float           # [rad/s]
    wheel_relative_angular_velocity: float   # [rad/s]
    wheel_absolute_angular_velocity: float   # [rad/s]
    motor_torque: float                      # [N·m]
    external_torque: float                   # [N·m] - signed at this instant
    rocket_angular_acceleration: float       # [rad/s²]


@dataclass
class RollSizing:
    J_rocket: float                       # [kg·m²]
    conditions: RollConditions
    motor_torque_amplitude: float         # [N·m] - plateau or asymptote
    maximum_motor_torque: float           # [N·m] - maximum magnitude during response
