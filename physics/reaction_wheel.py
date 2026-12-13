"""Build solid-disk and annular reaction wheels from their geometry."""

from math import isfinite, pi

from physics.mass_properties import calculate_solid_disk_roll_inertia
from physics.models import ReactionWheel, WheelModel


def build_reaction_wheel(
    model: WheelModel,
    diameter: float,
    height: float,
    density: float,
    inner_radius: float = 0.0,
) -> ReactionWheel:
    """Calculate mass and inertia from outer diameter, thickness, and inner radius."""
    if model not in ("solid_disk", "annulus"):
        raise ValueError(f"Unsupported wheel model: {model}")
    if not all(isfinite(value) and value > 0 for value in (diameter, height, density)):
        raise ValueError("Diameter, thickness, and density must be finite and positive.")
    outer_radius = diameter / 2
    if not isfinite(inner_radius):
        raise ValueError("Inner radius must be finite.")
    if model == "solid_disk":
        if inner_radius != 0:
            raise ValueError("A solid disk must have zero inner radius.")
        mass = density * pi * outer_radius**2 * height
        inertia = calculate_solid_disk_roll_inertia(mass, diameter)
    else:
        if not 0 < inner_radius < outer_radius:
            raise ValueError("Annulus radii must satisfy 0 < inner radius < outer radius.")
        mass = density * pi * height * (outer_radius - inner_radius) * (outer_radius + inner_radius)
        inertia = mass * (outer_radius**2 + inner_radius**2) / 2
    if not all(isfinite(value) and value > 0 for value in (mass, inertia)):
        raise ValueError("Invalid wheel mass or inertia.")
    return ReactionWheel(model=model, density=density, diameter=diameter,
                         height=height, mass=mass, J=inertia, inner_radius=inner_radius)
