"""Build rocket mass properties from component or shell inputs."""

from math import isfinite, pi, sqrt
from typing import Callable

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


def build_nose_shell(
    outer_radius: float,
    thickness: float,
    length: float,
    tube_height: float,
    density: float,
    shape: str,
) -> Rocket:
    """Integrate a nose shell with radial thickness; the tip may be solid."""
    if not all(isfinite(value) and value > 0 for value in (outer_radius, thickness, length, density)):
        raise ValueError("Nose dimensions and density must be finite and positive.")
    if thickness >= outer_radius:
        raise ValueError("Wall thickness must be smaller than the outer radius.")
    if not isfinite(tube_height) or tube_height < 0:
        raise ValueError("Tube height must be finite and non-negative.")
    if shape not in ("ogive", "parabolic"):
        raise ValueError("Unsupported nose shape.")
    if shape == "ogive" and length < outer_radius:
        raise ValueError("Tangent ogive length must be at least the outer radius.")

    # u runs from the nose tip (0) to its base (1).
    def normalized_radius(u: float) -> float:
        if shape == "parabolic":
            return u * (2 - u)
        if u == 0:
            return 0.0
        radius_of_curvature = (length**2 + outer_radius**2) / (2 * outer_radius)
        distance = length * (1 - u)
        root = sqrt(max(0.0, (radius_of_curvature - distance) * (radius_of_curvature + distance)))
        return (length * u * (length * (2 - u)) / (root + radius_of_curvature - outer_radius)) / outer_radius

    wall_ratio = thickness / outer_radius
    # Split at the solid-tip boundary so each part has a smooth integrand.
    low, high = 0.0, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        if normalized_radius(middle) < wall_ratio:
            low = middle
        else:
            high = middle
    boundary = (low + high) / 2

    def integrate(function: Callable[[float], float]) -> float:
        """Adaptive Simpson integration over each smooth part of the nose."""
        def segment(a: float, b: float) -> float:
            def simpson(left: float, right: float, fa: float, fm: float, fb: float) -> float:
                return (right - left) * (fa + 4 * fm + fb) / 6

            def refine(a: float, b: float, fa: float, fm: float, fb: float,
                       whole: float, tolerance: float, depth: int) -> float:
                mid = (a + b) / 2
                left_mid = (a + mid) / 2
                right_mid = (mid + b) / 2
                fl = function(left_mid)
                fr = function(right_mid)
                left = simpson(a, mid, fa, fl, fm)
                right = simpson(mid, b, fm, fr, fb)
                delta = left + right - whole
                if abs(delta) <= 15 * tolerance:
                    return left + right + delta / 15
                if depth == 0:
                    raise ValueError("Nose geometry integration did not converge.")
                return (refine(a, mid, fa, fl, fm, left, tolerance / 2, depth - 1)
                        + refine(mid, b, fm, fr, fb, right, tolerance / 2, depth - 1))

            mid = (a + b) / 2
            fa, fm, fb = function(a), function(mid), function(b)
            return refine(a, b, fa, fm, fb, simpson(a, b, fa, fm, fb), 1e-10, 24)

        return segment(0.0, boundary) + segment(boundary, 1.0)

    def area_factor(u: float) -> float:
        outer = normalized_radius(u)
        inner = max(0.0, outer - wall_ratio)
        return (outer - inner) * (outer + inner)

    def inertia_factor(u: float) -> float:
        outer = normalized_radius(u)
        inner = max(0.0, outer - wall_ratio)
        return area_factor(u) * (outer**2 + inner**2)

    area_integral = integrate(area_factor)
    first_moment_integral = integrate(lambda u: (1 - u) * area_factor(u))
    inertia_integral = integrate(inertia_factor)
    mass = density * pi * outer_radius**2 * length * area_integral
    inertia = density * pi * outer_radius**4 * length * inertia_integral / 2
    center = tube_height + length * first_moment_integral / area_integral
    if not all(isfinite(value) and value > 0 for value in (mass, inertia, center)):
        raise ValueError("Invalid nose mass properties.")
    return Rocket(mass=mass, J=inertia, center_of_mass=center)


def build_rocket_chassis(
    inner_diameter: float,
    thickness: float,
    material: RocketMaterial,
    total_height: float,
    nose_height: float,
    nose_shape: str,
    nose_material: str | None = None,
) -> tuple[Rocket, Rocket, Rocket]:
    """Build tube, nose, and complete chassis about their common roll axis."""
    if not isfinite(total_height) or not isfinite(nose_height) or not 0 < nose_height < total_height:
        raise ValueError("Nose height must be positive and smaller than total height.")
    tube_height = total_height - nose_height
    tube = build_rocket_from_hollow_cylinder(inner_diameter, thickness, material, tube_height)
    nose_densities = {"Alu": 2700.0, "PLA": 1240.0, "carbon_fiber": 1600.0}
    selected_nose_material = material if nose_material is None else nose_material
    if selected_nose_material not in nose_densities:
        raise ValueError("Unsupported nose material.")
    nose = build_nose_shell(inner_diameter / 2 + thickness, thickness, nose_height,
                            tube_height, nose_densities[selected_nose_material], nose_shape)
    total_mass = tube.mass + nose.mass
    chassis = Rocket(mass=total_mass, J=tube.J + nose.J,
                     center_of_mass=(tube.mass * tube.center_of_mass + nose.mass * nose.center_of_mass) / total_mass)
    return tube, nose, chassis
