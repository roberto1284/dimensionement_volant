"""Build reaction-wheel geometry from a required inertia."""

from math import isfinite, pi

from physics.mass_properties import calculate_solid_disk_mass_from_inertia
from physics.models import ReactionWheel, WheelModel


def calculate_solid_disk_height(inertia: float, diameter: float, density: float) -> float:
    """Return the axial height of a solid disk with the requested inertia."""
    for value in (inertia, diameter, density):
        if not isfinite(value) or value <= 0:
            raise ValueError("Inertia, diameter, and density must be finite and positive.")
    height = 32 * inertia / (density * pi * diameter**4)
    if not isfinite(height) or height <= 0:
        raise ValueError("Invalid disk height.")
    return height


def build_reaction_wheel(
    model: WheelModel,
    inertia: float,
    diameter: float,
    density: float,
) -> ReactionWheel:
    """Build an ideal wheel using the selected geometry model."""
    if model != "solid_disk":
        raise ValueError(f"Unsupported wheel model: {model}")
    if not isfinite(density) or density <= 0:
        raise ValueError("Density must be finite and positive.")
    mass = calculate_solid_disk_mass_from_inertia(inertia, diameter)
    height = calculate_solid_disk_height(inertia, diameter, density)
    if not all(isfinite(value) and value > 0 for value in (mass, height)):
        raise ValueError("Invalid wheel dimensions.")
    return ReactionWheel(
        model=model,
        density=density,
        diameter=diameter,
        height=height,
        mass=mass,
        J=inertia,
    )
