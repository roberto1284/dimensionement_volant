"""Build a solid reaction-wheel disk from its geometry."""

from math import isfinite, pi

from physics.mass_properties import calculate_solid_disk_roll_inertia
from physics.models import ReactionWheel, WheelModel


def build_reaction_wheel(
    model: WheelModel,
    diameter: float,
    height: float,
    density: float,
) -> ReactionWheel:
    """Calculate mass and roll inertia from disk diameter, thickness, and density."""
    if model != "solid_disk":
        raise ValueError(f"Unsupported wheel model: {model}")
    if not all(isfinite(value) and value > 0 for value in (diameter, height, density)):
        raise ValueError("Diameter, thickness, and density must be finite and positive.")
    mass = density * pi * (diameter / 2)**2 * height
    inertia = calculate_solid_disk_roll_inertia(mass, diameter)
    if not all(isfinite(value) and value > 0 for value in (mass, inertia)):
        raise ValueError("Invalid wheel mass or inertia.")
    return ReactionWheel(model=model, density=density, diameter=diameter,
                         height=height, mass=mass, J=inertia)
