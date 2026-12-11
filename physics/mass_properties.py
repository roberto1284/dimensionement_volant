"""Mass calculations for rocket components, shells, and reaction wheels."""

from math import isfinite, pi

from physics.models import RocketMaterial


ROCKET_MATERIAL_DENSITIES: dict[RocketMaterial, float] = {
    "Alu": 2700.0,
    "carbon_fiber": 1600.0,
}


def calculate_component_total_mass(components: dict) -> float:
    """Return the total mass of a component collection."""
    total_mass = 0.0
    for component in components.values():
        mass = component["mass"]
        if not isfinite(mass) or mass < 0:
            raise ValueError("Component mass must be finite and non-negative.")
        total_mass += mass
    if total_mass <= 0:
        raise ValueError("Total mass must be positive.")
    return total_mass


def calculate_hollow_cylinder_mass(
    inner_diameter: float,
    thickness: float,
    height: float,
    density: float,
) -> float:
    """Return the mass of a homogeneous hollow cylindrical shell."""
    for value in (inner_diameter, thickness, height, density):
        if not isfinite(value) or value <= 0:
            raise ValueError("Cylinder dimensions and density must be finite and positive.")
    inner_radius = inner_diameter / 2
    outer_radius = inner_radius + thickness
    volume = pi * height * (outer_radius**2 - inner_radius**2)
    mass = density * volume
    if not isfinite(mass) or mass <= 0:
        raise ValueError("Invalid cylinder mass.")
    return mass


def calculate_solid_disk_mass_from_inertia(inertia: float, diameter: float) -> float:
    """Return a solid disk mass for a prescribed inertia and diameter."""
    if not isfinite(inertia) or inertia <= 0:
        raise ValueError("Wheel inertia must be finite and positive.")
    if not isfinite(diameter) or diameter <= 0:
        raise ValueError("Diameter must be finite and positive.")
    mass = 8 * inertia / diameter**2
    if not isfinite(mass) or mass <= 0:
        raise ValueError("Invalid wheel mass.")
    return mass


# Center of mass

def calculate_component_center_of_mass(components: dict, total_mass: float) -> float:
    """Return the weighted center of mass measured from the rocket base."""
    if not isfinite(total_mass) or total_mass <= 0:
        raise ValueError("Total mass must be finite and positive.")
    first_moment = 0.0
    for component in components.values():
        mass = component["mass"]
        position = component["position"]
        if not isfinite(mass) or mass < 0:
            raise ValueError("Component mass must be finite and non-negative.")
        if not isfinite(position):
            raise ValueError("Component position must be finite.")
        first_moment += mass * position
    center = first_moment / total_mass
    if not isfinite(center):
        raise ValueError("Invalid center of mass.")
    return center


def calculate_hollow_cylinder_center_of_mass(height: float) -> float:
    """Return the center of mass of a uniform cylinder from its base."""
    if not isfinite(height) or height <= 0:
        raise ValueError("Cylinder height must be finite and positive.")
    return height / 2


# Roll inertia

def calculate_component_roll_inertia(components: dict) -> float:
    """Return the sum of component roll inertias; None means negligible."""
    total_inertia = 0.0
    for component in components.values():
        inertia = component["J"]
        if inertia is None:
            continue
        if not isfinite(inertia) or inertia < 0:
            raise ValueError("Component inertia must be finite and non-negative.")
        total_inertia += inertia
    if not isfinite(total_inertia):
        raise ValueError("Invalid total roll inertia.")
    return total_inertia


def calculate_hollow_cylinder_roll_inertia(
    inner_diameter: float,
    thickness: float,
    mass: float,
) -> float:
    """Return the roll inertia of a homogeneous hollow cylinder."""
    for value in (inner_diameter, thickness, mass):
        if not isfinite(value) or value <= 0:
            raise ValueError("Cylinder dimensions and mass must be finite and positive.")
    inner_radius = inner_diameter / 2
    outer_radius = inner_radius + thickness
    return 0.5 * mass * (outer_radius**2 + inner_radius**2)


def calculate_solid_disk_roll_inertia(mass: float, diameter: float) -> float:
    """Return the axial inertia of a uniform solid disk."""
    if not isfinite(mass) or mass <= 0:
        raise ValueError("Disk mass must be finite and positive.")
    if not isfinite(diameter) or diameter <= 0:
        raise ValueError("Disk diameter must be finite and positive.")
    return mass * diameter**2 / 8
