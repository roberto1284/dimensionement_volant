"""Mass properties of identical flat trapezoidal rocket fins."""

from math import isfinite

from physics.models import Rocket


FIN_MATERIAL_DENSITIES = {"aluminum": 2700.0, "birch_plywood": 680.0}


def build_fins(
    root_chord: float,
    tip_chord: float,
    sweep: float,
    span: float,
    thickness: float,
    count: int,
    bottom_from_tip: float,
    rocket_height: float,
    tube_height: float,
    tube_outer_radius: float,
    density: float,
) -> tuple[Rocket, Rocket]:
    """Return one fin and all fins; positions are measured from the rocket base."""
    if not all(isfinite(x) and x > 0 for x in (
        root_chord, tip_chord, span, thickness, rocket_height, tube_height, tube_outer_radius, density
    )):
        raise ValueError("Fin dimensions, rocket dimensions, and density must be finite and positive.")
    if not isfinite(sweep) or sweep < 0 or not isfinite(bottom_from_tip) or bottom_from_tip < 0:
        raise ValueError("Fin sweep and position must be finite and non-negative.")
    if not isinstance(count, int) or isinstance(count, bool) or count <= 0:
        raise ValueError("Fin count must be a positive integer.")
    root_bottom = rocket_height - bottom_from_tip
    root_top = root_bottom + root_chord
    tip_top = root_top - sweep
    tip_bottom = tip_top - tip_chord
    if not (0 <= root_bottom < root_top <= tube_height and 0 <= tip_bottom < tip_top <= tube_height):
        raise ValueError("Fin root and tip must lie between the rocket base and the top of the tube.")

    # Linear chord and position make these integrands at most cubic; Simpson's rule is exact.
    def section(u: float) -> tuple[float, float, float]:
        chord = root_chord + (tip_chord - root_chord) * u
        top = root_top - sweep * u
        radius = tube_outer_radius + span * u
        return chord, top - chord / 2, radius

    root, middle, tip = section(0.0), section(0.5), section(1.0)
    area = span * (root_chord + tip_chord) / 2
    mass = density * thickness * area
    first_moment = span * sum(weight * chord * z for weight, (chord, z, _) in
                              zip((1, 4, 1), (root, middle, tip))) / 6
    radial_second_moment = span * sum(
        weight * chord * (radius**2 + thickness**2 / 12)
        for weight, (chord, _, radius) in zip((1, 4, 1), (root, middle, tip))
    ) / 6
    inertia = density * thickness * radial_second_moment
    one = Rocket(mass=mass, J=inertia, center_of_mass=first_moment / area)
    group = Rocket(mass=count * mass, J=count * inertia, center_of_mass=one.center_of_mass)
    if not all(isfinite(value) for value in (one.mass, one.J, one.center_of_mass, group.mass, group.J)):
        raise ValueError("Invalid fin mass properties.")
    return one, group
