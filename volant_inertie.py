"""Simplified one-axis roll dynamics and solid-disk sizing."""

from dataclasses import dataclass
from math import ceil, isclose, isfinite, pi
from typing import Literal


RocketMaterial = Literal["Alu", "carbon_fiber"]
ROCKET_MATERIAL_DENSITIES: dict[RocketMaterial, float] = {
    "Alu": 2700.0,          # [kg/m³]
    "carbon_fiber": 1600.0, # [kg/m³] - nominal carbon/epoxy composite
}


@dataclass
class Rocket:
    mass: float             # [kg]
    J: float                # [kg·m²] - without the reaction wheel rotor
    center_of_mass: float   # [m]

    @classmethod
    def calculate_from_internal_components(
        cls,
        internal_components: dict,
    ) -> "Rocket":
        """Calculate the global mass properties of the rocket."""

        total_mass = 0.0
        first_moment = 0.0
        J_total = 0.0

        # Calculate total mass, first moment of mass and roll inertia
        for component in internal_components.values():

            mass_i = component["mass"]
            position_i = component["position"]
            J_i = component["J"]

            if not isfinite(mass_i) or mass_i < 0:
                raise ValueError("Component mass must be finite and non-negative.")

            if not isfinite(position_i):
                raise ValueError("Component position must be finite.")

            total_mass += mass_i
            first_moment += mass_i * position_i

            if J_i is not None:
                if not isfinite(J_i) or J_i < 0:
                    raise ValueError("Component inertia must be finite and non-negative.")

                J_total += J_i

        if total_mass <= 0:
            raise ValueError("Total mass must be positive.")

        # Calculate global center of mass
        center_of_mass = first_moment / total_mass

        return cls(
            mass=total_mass,
            J=J_total,
            center_of_mass=center_of_mass,
        )


    @classmethod
    def calculate_from_simplified(
        cls,
        inner_diameter: float,
        thickness: float,
        material: RocketMaterial,
        height: float,
    ) -> "Rocket":
        """Calculate the mass properties of a homogeneous hollow cylinder."""

        for value in (inner_diameter, thickness, height):
            if not isfinite(value) or value <= 0:
                raise ValueError("Cylinder dimensions must be finite and positive.")

        if material not in ROCKET_MATERIAL_DENSITIES:
            raise ValueError("Unsupported rocket material.")

        density = ROCKET_MATERIAL_DENSITIES[material]
        inner_radius = inner_diameter / 2
        outer_radius = inner_radius + thickness

        # Calculate the shell volume and roll inertia
        volume = pi * height * thickness * (outer_radius + inner_radius)
        mass = density * volume
        J = 0.5 * mass * (outer_radius**2 + inner_radius**2)
        center_of_mass = height / 2

        if not all(isfinite(value) and value > 0 for value in (mass, J, center_of_mass)):
            raise ValueError("Invalid cylinder mass properties.")

        return cls(
            mass=mass,
            J=J,
            center_of_mass=center_of_mass,
        )


@dataclass
class RollConditions:
    angular_velocity: float       # [rad/s] - initial rocket velocity
    angular_acceleration: float   # [rad/s²] - bare rocket, before control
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
    model: Literal["solid_disk"]
    density: float          # [kg/m³]
    diameter: float         # [m]
    height: float           # [m]
    mass: float             # [kg]
    J: float                # [kg·m²]

    @classmethod
    def calculate_from_inertia(
        cls,
        model: Literal["solid_disk"],
        J: float,
        diameter: float,
        density: float,
    ) -> "ReactionWheel":
        """Calculate the ideal rotor geometry for a prescribed roll inertia."""

        if not isfinite(J) or J <= 0:
            raise ValueError("Wheel inertia must be finite and positive.")

        if not isfinite(diameter) or diameter <= 0:
            raise ValueError("Diameter must be finite and positive.")

        if not isfinite(density) or density <= 0:
            raise ValueError("Density must be finite and positive.")

        # Select the geometric model
        if model == "solid_disk":
            height = 32 * J / (density * pi * diameter**4)
            mass = 8 * J / diameter**2
        else:
            raise ValueError(f"Unsupported wheel model: {model}")

        return cls(
            model=model,
            density=density,
            diameter=diameter,
            height=height,
            mass=mass,
            J=J,
        )


@dataclass
class RollState:
    time: float                           # [s]
    rocket_angular_velocity: float        # [rad/s]
    wheel_relative_angular_velocity: float  # [rad/s]
    wheel_absolute_angular_velocity: float  # [rad/s]


@dataclass
class RollSizing:
    J_rocket: float                     # [kg·m²]
    conditions: RollConditions
    max_wheel_angular_velocity: float   # [rad/s] - relative to rocket
    external_torque: float              # [N·m] - signed
    motor_torque: float                 # [N·m] - signed torque on rotor
    control_angular_acceleration: float  # [rad/s²]
    angular_impulse: float              # [N·m·s] - signed
    minimum_J: float                    # [kg·m²]

    @classmethod
    def calculate_from_rocket(
        cls,
        rocket: Rocket,
        conditions: RollConditions,
        max_wheel_angular_velocity: float,
    ) -> "RollSizing":
        """Calculate the ideal constant-torque roll-control requirements."""

        if not isfinite(rocket.J) or rocket.J <= 0:
            raise ValueError("Rocket roll inertia must be finite and positive.")

        if not isfinite(max_wheel_angular_velocity) or max_wheel_angular_velocity <= 0:
            raise ValueError("Maximum wheel velocity must be finite and positive.")

        angular_velocity = conditions.angular_velocity
        angular_acceleration = conditions.angular_acceleration
        response_time = conditions.response_time

        # Restrict V1 to a wheel speed limit above the initial body speed
        if max_wheel_angular_velocity <= abs(angular_velocity):
            raise ValueError("V1 requires the wheel speed limit to exceed the initial rocket speed.")

        # Estimate the constant external torque from the bare rocket
        external_torque = rocket.J * angular_acceleration

        # Calculate the constant acceleration needed to stop the roll
        control_angular_acceleration = -angular_velocity / response_time

        # Calculate the torque on the rotor and the angular impulse
        motor_torque = external_torque - rocket.J * control_angular_acceleration
        angular_impulse = motor_torque * response_time

        # Calculate the minimum inertia from the relative speed limit
        if angular_impulse == 0:
            minimum_J = 0.0
        else:
            direction = 1.0 if angular_impulse > 0 else -1.0
            minimum_J = abs(angular_impulse) / (
                max_wheel_angular_velocity - direction * angular_velocity
            )

        return cls(
            J_rocket=rocket.J,
            conditions=conditions,
            max_wheel_angular_velocity=max_wheel_angular_velocity,
            external_torque=external_torque,
            motor_torque=motor_torque,
            control_angular_acceleration=control_angular_acceleration,
            angular_impulse=angular_impulse,
            minimum_J=minimum_J,
        )

    def simulate(
        self,
        reaction_wheel: ReactionWheel,
    ) -> list[RollState]:
        """Sample the exact constant-torque solution at time intervals dt."""

        if not isfinite(reaction_wheel.J) or reaction_wheel.J <= 0:
            raise ValueError("Wheel inertia must be finite and positive.")

        angular_velocity = self.conditions.angular_velocity
        response_time = self.conditions.response_time
        dt = self.conditions.dt

        final_wheel_velocity = angular_velocity + self.angular_impulse / reaction_wheel.J
        if abs(final_wheel_velocity) > self.max_wheel_angular_velocity and not isclose(
            abs(final_wheel_velocity), self.max_wheel_angular_velocity, rel_tol=1e-12
        ):
            raise ValueError("Wheel inertia is insufficient for the specified speed limit.")

        # Include the exact final time even when dt does not divide it
        times = [step * dt for step in range(ceil(response_time / dt))
                 if step * dt < response_time]
        times.append(response_time)

        states: list[RollState] = []

        for time in times:
            rocket_angular_velocity = angular_velocity * (1 - time / response_time)
            wheel_absolute_angular_velocity = (
                angular_velocity + self.motor_torque * time / reaction_wheel.J
            )
            wheel_relative_angular_velocity = (
                wheel_absolute_angular_velocity - rocket_angular_velocity
            )

            states.append(
                RollState(
                    time=time,
                    rocket_angular_velocity=rocket_angular_velocity,
                    wheel_relative_angular_velocity=wheel_relative_angular_velocity,
                    wheel_absolute_angular_velocity=wheel_absolute_angular_velocity,
                )
            )

        return states
