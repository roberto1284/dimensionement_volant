"""Build rocket mass properties from component or shell inputs."""

from math import isfinite

from physics.mass_properties import (
    ROCKET_MATERIAL_DENSITIES,
    calculate_component_center_of_mass,
    calculate_component_roll_inertia,
    calculate_component_total_mass,
    calculate_hollow_cylinder_center_of_mass,
    calculate_hollow_cylinder_mass,
    calculate_hollow_cylinder_roll_inertia,
)
from physics.models import Rocket, RocketMaterial


def build_rocket_from_components(components: dict) -> Rocket:
    """Build a rocket from its fixed components."""
    total_mass = calculate_component_total_mass(components)
    center = calculate_component_center_of_mass(components, total_mass)
    inertia = calculate_component_roll_inertia(components)
    return Rocket(mass=total_mass, J=inertia, center_of_mass=center)


def build_rocket_from_hollow_cylinder(
    inner_diameter: float,
    thickness: float,
    material: RocketMaterial,
    height: float,
) -> Rocket:
    """Build rocket mass properties from a uniform hollow cylinder shell."""
    if material not in ROCKET_MATERIAL_DENSITIES:
        raise ValueError("Unsupported rocket material.")
    density = ROCKET_MATERIAL_DENSITIES[material]
    mass = calculate_hollow_cylinder_mass(inner_diameter, thickness, height, density)
    inertia = calculate_hollow_cylinder_roll_inertia(inner_diameter, thickness, mass)
    center = calculate_hollow_cylinder_center_of_mass(height)
    if not all(isfinite(value) and value > 0 for value in (mass, inertia, center)):
        raise ValueError("Invalid cylinder mass properties.")
    return Rocket(mass=mass, J=inertia, center_of_mass=center)
