"""Console-only input, navigation, and result display for the sizing model."""

from math import isfinite, pi
from typing import Any, Callable

from interface.config_loader import (
    load_chassis_default, load_fins_default, load_wheel_default, save_default_section,
)
from physics.dynamics import (
    calculate_mechanical_power,
    calculate_rocket_net_torque,
)
from physics.mass_properties import ROCKET_MATERIAL_DENSITIES
from physics.fins import FIN_MATERIAL_DENSITIES, build_fins
from physics.models import RollConditions, RollSizing, Rocket
from physics.reaction_wheel import build_reaction_wheel
from physics.rocket import build_rocket_chassis, build_rocket_from_components
from physics.sizing import calculate_roll_sizing
from physics.simulation import simulate_roll


MODELS = {"1": "solid_disk"}
MATERIALS = {
    "1": ("Aluminum", 2700.0),
    "2": ("PLA - solid 3D print", 1240.0),
}

ROCKET_MATERIALS = {"1": "Alu", "2": "carbon_fiber"}
ROCKET_MATERIAL_LABELS = {
    "Alu": "Aluminum",
    "carbon_fiber": "Carbon/epoxy composite",
}
NOSE_MATERIALS = {"1": ("Aluminum", "Alu", 2700.0), "2": ("PLA - solid 3D print", "PLA", 1240.0)}
FIN_MATERIALS = {"1": ("Aluminum", "aluminum"), "2": ("Birch plywood", "birch_plywood")}
FieldReader = Callable[[Any, dict[str, Any]], Any]


def translate_error(error: Exception) -> str:
    if isinstance(error, (OverflowError, ZeroDivisionError)):
        return "Numerical calculation out of range. Check the inputs."
    return str(error)


class Back(Exception):
    """Navigate to the previous prompt, menu, or wizard section."""


class Console:
    """Collect inputs and display results without owning the workflow order."""

    def start(self) -> None:
        print("=== REACTION WHEEL SIZING ===")
        print(
            "SI units internally. Angular inputs use deg/s and deg/s². "
            "[b] Back; Enter keeps the value in brackets."
        )

    def read_text(
        self,
        prompt: str,
        default: str | None = None,
        *,
        allow_back_action: bool = False,
    ) -> str:
        """Read text; allow back and preserve an existing value with Enter."""
        suffix = f" [{default}]" if default is not None else ""
        while True:
            value = input(f"{prompt}{suffix}: ").strip()
            if value.lower() in ("b", "back"):
                if allow_back_action:
                    return "back"
                raise Back
            if not value and default is not None:
                return default
            if value:
                return value
            print("Enter a value or type b to go back.")

    def read_float(
        self,
        prompt: str,
        default: float | None = None,
        minimum: float | None = None,
        strictly_positive: bool = False,
    ) -> float:
        """Read a finite number with optional physical bounds."""
        while True:
            value = self.read_text(prompt, None if default is None else str(default))
            try:
                number = float(value.replace(",", "."))
                if not isfinite(number):
                    raise ValueError
                if strictly_positive and number <= 0:
                    raise ValueError
                if minimum is not None and number < minimum:
                    raise ValueError
                return number
            except ValueError:
                print("Invalid value. Enter a finite number", end="")
                if strictly_positive:
                    print(" greater than zero.")
                elif minimum is not None:
                    print(f" greater than or equal to {minimum}.")
                else:
                    print(".")

    def choose(
        self,
        prompt: str,
        options: dict[str, str],
        default: str | None = None,
    ) -> str:
        for key, label in options.items():
            print(f"  [{key}] {label}")
        while True:
            value = self.read_text(prompt, default)
            if value in options:
                return value
            print("Select a number from the list.")

    def select_default(self, label: str, loader: Callable[[], dict]) -> tuple[dict, bool]:
        """Offer a valid default or continue with manual inputs if it is unavailable."""
        try:
            default = loader()
        except ValueError as error:
            print(f"{error}\nEnter {label} properties manually.")
            return {}, True
        print(f"\n=== {label.upper()} DEFAULT ===")
        if label == "chassis":
            material = ROCKET_MATERIAL_LABELS[ROCKET_MATERIALS[default["material_key"]]]
            shape = "tangent ogive" if default["nose_key"] == "1" else "parabolic"
            print(f"Inner diameter: {default['inner_diameter']:g} m | "
                  f"Wall: {default['thickness']:g} m | Total height: {default['total_height']:g} m")
            print(f"Nose: {shape}, {default['nose_height']:g} m | Material: {material}")
            print(f"Nose material: {NOSE_MATERIALS[default['nose_material_key']][0]}")
        elif label == "fins":
            material = FIN_MATERIALS[default["material_key"]][0]
            print(f"Count: {default['count']} | Root: {default['root_chord'] * 1000:g} mm | "
                  f"Tip: {default['tip_chord'] * 1000:g} mm | Sweep: {default['sweep'] * 1000:g} mm")
            print(f"Span: {default['span'] * 1000:g} mm | Thickness: {default['thickness'] * 1000:g} mm | "
                  f"Bottom from tip: {default['bottom_from_tip'] * 1000:g} mm | {material}")
        elif label == "wheel":
            material = MATERIALS[default["material_key"]][0]
            print(f"Solid disk | Material: {material} | Thickness: {default['wheel_height']:g} m")
        choice = self.choose("Choice", {"1": "Use default", "2": "Edit default"}, "1")
        return default, choice == "2"

    def offer_save_default(self, section: str, values: dict) -> None:
        """Save confirmed properties only when requested."""
        choice = self.choose("Save as new default?", {"1": "No", "2": "Yes"}, "1")
        if choice == "2":
            try:
                save_default_section(section, values)
                print(f"{section.capitalize()} default saved.")
            except ValueError as error:
                print(f"Save error: {error}")

    def _read_form(
        self,
        fields: list[tuple[str, FieldReader]],
    ) -> dict[str, Any]:
        """Read a sequence of fields; back revisits the preceding field."""
        values: dict[str, Any] = {}
        index = 0
        while index < len(fields):
            name, reader = fields[index]
            try:
                values[name] = reader(values.get(name), values)
                index += 1
            except Back:
                if index == 0:
                    raise
                index -= 1
        return values

    def read_component(
        self,
        components: dict,
        old_name: str | None = None,
    ) -> tuple[str, dict]:
        """Read one component; commit only after all fields have been entered."""
        previous = components.get(old_name, {})

        def read_name(current: Any, _: dict[str, Any]) -> str:
            default = current if current is not None else old_name
            while True:
                name = self.read_text("Name", default)
                if name not in components or name == old_name:
                    return name
                print("A component already has that name.")

        values = self._read_form([
            ("name", read_name),
            (
                "mass",
                lambda current, _: self.read_float(
                    "Mass [kg]",
                    current if current is not None else previous.get("mass"),
                    strictly_positive=True,
                ),
            ),
            (
                "position",
                lambda current, _: self.read_float(
                    "Center of mass height from the base [m]",
                    current if current is not None else previous.get("position"),
                    minimum=0.0,
                ),
            ),
            (
                "J",
                lambda current, _: self.read_float(
                    "Roll inertia J [kg·m²] (0 = negligible)",
                    current if current is not None else (
                        (previous.get("J") or 0.0) if previous else None
                    ),
                    minimum=0.0,
                ),
            ),
        ])
        inertia = values["J"]
        return values["name"], {
            "mass": values["mass"],
            "position": values["position"],
            "J": None if inertia == 0 else inertia,
        }

    def show_components(self, components: dict) -> None:
        print("\nRegistered components:")
        if not components:
            print("  (none)")
        for index, (name, component) in enumerate(components.items(), 1):
            inertia = component["J"]
            inertia_text = "negligible" if inertia is None else f"{inertia:.8g} kg·m²"
            print(
                f"  [{index}] {name}: {component['mass']:.8g} kg | "
                f"z = {component['position']:.8g} m | J = {inertia_text}"
            )

    def component_name(self, components: dict) -> str:
        options = {str(index): name for index, name in enumerate(components, 1)}
        return options[self.choose("Component", options)]

    def edit_components(self, components: dict) -> None:
        """Add, edit or remove components; c validates the current assembly."""
        while True:
            self.show_components(components)
            print("\n[1] Add  [2] Edit  [3] Delete  [c] Continue  [b] Back")
            action = self.read_text("Action", allow_back_action=True).lower()
            if action == "back":
                raise Back

            try:
                if action in ("1", "add"):
                    name, component = self.read_component(components)
                    components[name] = component
                elif action in ("2", "edit"):
                    if not components:
                        print("No components to edit.")
                        continue
                    old_name = self.component_name(components)
                    name, component = self.read_component(components, old_name)
                    if name != old_name:
                        del components[old_name]
                    components[name] = component
                elif action in ("3", "delete"):
                    if not components:
                        print("No components to delete.")
                        continue
                    name = self.component_name(components)
                    if self.choose(f"Delete {name}?", {"1": "Yes", "2": "No"}, "2") == "1":
                        del components[name]
                elif action in ("c", "ok"):
                    if components:
                        build_rocket_from_components(components)
                    return
                else:
                    print("Unknown action.")
            except Back:
                # Back during an operation returns to the component list.
                continue
            except ValueError as error:
                print(f"Error: {translate_error(error)}")

    def configure_rocket(self, config: dict) -> None:
        """Define the chassis first, then optionally add fixed components."""
        print("\n=== 1. ROCKET CHASSIS ===")
        default, edit = self.select_default("chassis", load_chassis_default)
        old = config.get("chassis_inputs", default)
        nose_shapes = {"1": "ogive", "2": "parabolic"}
        if edit:
            values = self._read_form([
                ("inner_diameter", lambda current, _: self.read_float(
                    "Tube inner diameter [m]",
                    current if current is not None else old.get("inner_diameter"),
                    strictly_positive=True,
                )),
                ("thickness", lambda current, _: self.read_float(
                    "Radial wall thickness [m]",
                    current if current is not None else old.get("thickness"),
                    strictly_positive=True,
                )),
                ("total_height", lambda current, _: self.read_float(
                    "Total rocket height [m]",
                    current if current is not None else old.get("total_height"),
                    strictly_positive=True,
                )),
                ("nose_height", lambda current, _: self.read_float(
                    "Nose height [m]",
                    current if current is not None else old.get("nose_height"),
                    strictly_positive=True,
                )),
                ("nose_key", lambda current, _: self.choose(
                    "Nose shape", {"1": "Tangent ogive", "2": "Parabolic"},
                    current if current is not None else old.get("nose_key"),
                )),
                ("material_key", lambda current, _: self.choose(
                    "Tube material",
                    {key: f"{ROCKET_MATERIAL_LABELS[value]} ({ROCKET_MATERIAL_DENSITIES[value]:g} kg/m³)"
                     for key, value in ROCKET_MATERIALS.items()},
                    current if current is not None else old.get("material_key"),
                )),
                ("nose_material_key", lambda current, _: self.choose(
                    "Nose material",
                    {key: f"{name} ({density:g} kg/m³)"
                     for key, (name, _, density) in NOSE_MATERIALS.items()},
                    current if current is not None else old.get("nose_material_key"),
                )),
            ])
        else:
            values = default
        tube, nose, chassis = build_rocket_chassis(
            inner_diameter=values["inner_diameter"],
            thickness=values["thickness"],
            material=ROCKET_MATERIALS[values["material_key"]],
            total_height=values["total_height"],
            nose_height=values["nose_height"],
            nose_shape=nose_shapes[values["nose_key"]],
            nose_material=NOSE_MATERIALS[values["nose_material_key"]][1],
        )
        print(f"\nTube: mass={tube.mass:.6g} kg | J={tube.J:.6g} kg·m²")
        print(f"Nose: mass={nose.mass:.6g} kg | J={nose.J:.6g} kg·m²")
        print(f"Chassis: mass={chassis.mass:.6g} kg | J={chassis.J:.6g} kg·m² | "
              f"CM={chassis.center_of_mass:.6g} m")
        print("Nose wall thickness is radial; the tip may be solid.")
        if edit:
            self.offer_save_default("rocket", values)

        config.update(chassis_inputs=values, tube=tube, nose=nose, chassis=chassis,
                      diameter=values["inner_diameter"])

    def configure_fins(self, config: dict) -> None:
        """Define identical fins, then optionally include other fixed components."""
        print("\n=== 2. FINS ===")
        default, edit = self.select_default("fins", load_fins_default)
        old = config.get("fin_inputs", default)

        def read_length(name: str, prompt: str, current: Any, positive: bool = True) -> float:
            value = current if current is not None else old.get(name)
            default_mm = None if value is None else value * 1000
            return self.read_float(prompt, default_mm, minimum=None if positive else 0.0,
                                   strictly_positive=positive) / 1000

        def read_count(current: Any, _: dict[str, Any]) -> int:
            previous = current if current is not None else old.get("count")
            while True:
                value = self.read_text("Number of fins", None if previous is None else str(previous))
                try:
                    count = int(value)
                    if count > 0:
                        return count
                except ValueError:
                    pass
                print("Enter a positive whole number.")

        if edit:
            values = self._read_form([
                ("root_chord", lambda current, _: read_length("root_chord", "Root chord m [mm]", current)),
                ("tip_chord", lambda current, _: read_length("tip_chord", "Tip chord n [mm]", current)),
                ("sweep", lambda current, _: read_length("sweep", "Leading-edge sweep p [mm]", current, False)),
                ("span", lambda current, _: read_length("span", "Radial span E [mm]", current)),
                ("thickness", lambda current, _: read_length("thickness", "Fin thickness [mm]", current)),
                ("count", read_count),
                ("bottom_from_tip", lambda current, _: read_length(
                    "bottom_from_tip", "Root bottom position from rocket tip [mm]", current, False
                )),
                ("material_key", lambda current, _: self.choose(
                    "Fin material",
                    {key: f"{name} ({FIN_MATERIAL_DENSITIES[material]:g} kg/m³)"
                     for key, (name, material) in FIN_MATERIALS.items()},
                    current if current is not None else old.get("material_key"),
                )),
            ])
        else:
            values = default
        inputs = config["chassis_inputs"]
        material = FIN_MATERIALS[values["material_key"]][1]
        one, fins = build_fins(
            root_chord=values["root_chord"], tip_chord=values["tip_chord"],
            sweep=values["sweep"], span=values["span"], thickness=values["thickness"],
            count=values["count"], bottom_from_tip=values["bottom_from_tip"],
            rocket_height=inputs["total_height"],
            tube_height=inputs["total_height"] - inputs["nose_height"],
            tube_outer_radius=inputs["inner_diameter"] / 2 + inputs["thickness"],
            density=FIN_MATERIAL_DENSITIES[material],
        )
        print(f"One fin: mass={one.mass:.6g} kg | J={one.J:.6g} kg·m²")
        print(f"{values['count']} fins: mass={fins.mass:.6g} kg | J={fins.J:.6g} kg·m² | "
              f"CM={fins.center_of_mass:.6g} m from base")
        if edit:
            self.offer_save_default("fins", values)

        components = {name: dict(component) for name, component in
                      config.get("extra_components", {}).items()}
        choice = self.choose(
            "Additional fixed components", {"1": "None", "2": "Add or edit components"},
            "2" if components else "1",
        )
        if choice == "2":
            print("Enter only additional fixed components; chassis and fins are already included.")
            print("All inertias must be about the rocket roll axis; exclude the wheel rotor.")
            self.edit_components(components)
        else:
            components = {}

        chassis = config["chassis"]
        mass = chassis.mass + fins.mass
        moment = chassis.mass * chassis.center_of_mass + fins.mass * fins.center_of_mass
        inertia = chassis.J + fins.J
        if components:
            extra = build_rocket_from_components(components)
            mass += extra.mass
            moment += extra.mass * extra.center_of_mass
            inertia += extra.J
        rocket = Rocket(mass=mass, J=inertia, center_of_mass=moment / mass)
        config.update(fin_inputs=values, fin=one, fins=fins, extra_components=components, rocket=rocket)
        print(f"Total rocket: mass={rocket.mass:.6g} kg | J={rocket.J:.6g} kg·m² | "
              f"CM={rocket.center_of_mass:.6g} m")

    def configure_wheel(self, config: dict) -> None:
        print("\n=== 3. REACTION WHEEL ===")
        print(f"Wheel diameter (no clearance): {config['diameter']:g} m")
        default, edit = self.select_default("wheel", load_wheel_default)
        if edit:
            values = self._read_form([
                ("model_key", lambda current, _: self.choose(
                    "Model", {"1": "Solid disk"},
                    current if current is not None else config.get("model_key", default.get("model_key")),
                )),
                ("material_key", lambda current, _: self.choose(
                    "Material",
                    {key: f"{name} ({density:g} kg/m³)" for key, (name, density) in MATERIALS.items()},
                    current if current is not None else config.get("material_key", default.get("material_key")),
                )),
                ("height", lambda current, _: self.read_float(
                    "Disk axial thickness [m]",
                    current if current is not None else config.get("wheel_height", default.get("wheel_height")),
                    strictly_positive=True,
                )),
            ])
            wheel_config = {"model_key": values["model_key"], "material_key": values["material_key"],
                            "wheel_height": values["height"]}
            self.offer_save_default("wheel", wheel_config)
        else:
            wheel_config = default
        config.update(wheel_config)
        material, _ = MATERIALS[wheel_config["material_key"]]
        print(f"Wheel: solid disk, {material}, thickness={wheel_config['wheel_height']:g} m")

    def configure_conditions(self, config: dict) -> None:
        print("\n=== 4. INITIAL CONDITIONS AND MOTOR RESPONSE ===")
        print("Enter signed rocket velocity and acceleration before control.")
        old = config.get("conditions")
        profiles = {"1": "Linear ramp", "2": "Exponential response"}
        profile_keys = {"1": "linear", "2": "exponential"}

        def read_motor_time(current: Any, values: dict[str, Any]) -> float:
            profile = profile_keys[values["profile"]]
            label = "Ramp rise time [s]" if profile == "linear" else "Exponential time constant [s]"
            default = current
            if default is None and old and old.motor_profile == profile:
                default = old.motor_time
            return self.read_float(label, default, strictly_positive=True)

        fields = [
            ("velocity", lambda current, _: self.read_float(
                "Initial angular velocity [deg/s]",
                current if current is not None else (old.angular_velocity * 180 / pi if old else None),
            )),
            ("acceleration", lambda current, _: self.read_float(
                "Initial angular acceleration [deg/s²]",
                current if current is not None else (old.angular_acceleration * 180 / pi if old else None),
            )),
            ("response_time", lambda current, _: self.read_float(
                "Response time [s]", current if current is not None else (old.response_time if old else None),
                strictly_positive=True,
            )),
            ("dt", lambda current, _: self.read_float(
                "Time step dt [s]", current if current is not None else (old.dt if old else None),
                strictly_positive=True,
            )),
            ("profile", lambda current, _: self.choose(
                "Motor response", profiles,
                current if current is not None else config.get("motor_profile_key"),
            )),
            ("motor_time", read_motor_time),
        ]
        values = self._read_form(fields)
        config["conditions"] = RollConditions(
            angular_velocity=values["velocity"] * pi / 180,
            angular_acceleration=values["acceleration"] * pi / 180,
            response_time=values["response_time"], dt=values["dt"],
            motor_profile=profile_keys[values["profile"]], motor_time=values["motor_time"],
        )
        config["motor_profile_key"] = values["profile"]

    def run(self, config: dict) -> None:
        """Display ideal requirements and plot the simulated motion."""
        rocket = config["rocket"]
        conditions = config["conditions"]
        _, density = MATERIALS[config["material_key"]]
        wheel = build_reaction_wheel(
            model=MODELS[config["model_key"]], diameter=config["diameter"],
            height=config["wheel_height"], density=density,
        )
        sizing = calculate_roll_sizing(rocket, conditions)

        print("\n=== SYSTEM PROPERTIES ===")
        print(f"Rocket mass                        : {rocket.mass:.3g} kg")
        print(f"Rocket roll inertia (without rotor): {rocket.J:.3g} kg·m²")
        print(f"Wheel mass                         : {wheel.mass:.3g} kg")
        print(f"Wheel inertia                      : {wheel.J:.3g} kg·m²")
        print("\n=== IDEAL MOTOR PROPERTIES ===")
        print(f"Maximum motor torque magnitude     : {sizing.maximum_motor_torque:.3g} N·m")
        if conditions.motor_profile == "exponential":
            print(f"Asymptotic torque (signed)         : {sizing.motor_torque_amplitude:.3g} N·m")
        print(f"Maneuver duration                  : {conditions.response_time:.3g} s")

        if conditions.response_time / conditions.dt > 1_000_000:
            print("Maximum wheel speed and mechanical power: unavailable (simulation skipped).")
            print("Simulation skipped: more than one million steps. Increase dt.")
            return
        states = simulate_roll(sizing, wheel)
        max_speed_rpm = max(abs(state.wheel_relative_angular_velocity) for state in states) * 60 / (2 * pi)
        max_power = max(
            calculate_mechanical_power(state.motor_torque, state.wheel_relative_angular_velocity)
            for state in states
        )
        print(f"Maximum relative wheel speed       : {max_speed_rpm:.3g} rpm")
        print(f"Maximum mechanical power (signed)  : {max_power:.3g} W")
        print("Speed and power maxima are based on simulated samples.")
        self.plot_simulation(states, sizing, conditions)

    def plot_simulation(
        self,
        states: list,
        sizing: RollSizing,
        conditions: RollConditions,
    ) -> None:
        """Plot rocket motion and motor demand in one six-panel figure."""
        try:
            import matplotlib.pyplot as plt
        except ImportError:
            print("Plot unavailable. Install matplotlib to display the simulation plot.")
            return

        times = [state.time for state in states]
        pre_times = [
            -conditions.response_time * fraction
            for fraction in (0.20, 0.15, 0.10, 0.05)
        ]
        rocket_plots = (
            ([state.rocket_angular_velocity * 180 / pi for state in states],
             conditions.angular_velocity * 180 / pi, "Angular speed [deg/s]"),
            ([calculate_rocket_net_torque(sizing.external_torque, state.motor_torque)
              for state in states], sizing.external_torque, "Net torque [N·m]"),
            ([state.rocket_angular_acceleration * 180 / pi for state in states],
             conditions.angular_acceleration * 180 / pi, "Angular acceleration [deg/s²]"),
        )
        motor_plots = (
            ([state.wheel_relative_angular_velocity * 180 / pi for state in states],
             0.0, "Relative wheel speed [deg/s]"),
            ([state.motor_torque for state in states], 0.0, "Motor torque [N·m]"),
            ([calculate_mechanical_power(state.motor_torque, state.wheel_relative_angular_velocity)
              for state in states], 0.0, "Mechanical power [W]"),
        )

        figure, axes = plt.subplots(3, 2, sharex=True, figsize=(14, 9), layout="constrained")
        for column, (plots, color) in enumerate(((rocket_plots, "tab:blue"),
                                                 (motor_plots, "tab:green"))):
            for row, (values, initial_value, label) in enumerate(plots):
                axis = axes[row, column]
                axis.plot(times, values, color=color, label=label)
                axis.plot(
                    pre_times, [initial_value] * len(pre_times),
                    linestyle="--", marker="o", markersize=3, color=color,
                    label="Before t=0 (initial reference)",
                )
                axis.axvline(0, color="gray", linewidth=0.8, alpha=0.7)
                axis.set_ylabel(label)
                axis.minorticks_on()
                axis.grid(True, which="major", alpha=0.35, linewidth=0.8)
                axis.grid(True, which="minor", alpha=0.15, linewidth=0.5)
                axis.legend(loc="best", fontsize="small")
        axes[0, 0].set_title("Rocket motion", color="tab:blue")
        axes[0, 1].set_title("Motor and wheel demand", color="tab:green")
        axes[2, 0].set_xlabel("Time [s]")
        axes[2, 1].set_xlabel("Time [s]")
        figure.suptitle("Ideal roll-control simulation")
        plt.show()

    def review(self, config: dict) -> str:
        rocket = config["rocket"]
        conditions = config["conditions"]
        material, density = MATERIALS[config["material_key"]]
        print("\n=== 5. REVIEW ===")
        tube = config["tube"]
        nose = config["nose"]
        chassis = config["chassis"]
        inputs = config["chassis_inputs"]
        nose_label = "Tangent ogive" if inputs["nose_key"] == "1" else "Parabolic"
        shell_material = ROCKET_MATERIALS[inputs["material_key"]]
        print(f"Chassis: tube={ROCKET_MATERIAL_LABELS[shell_material]}, nose={nose_label} "
              f"({NOSE_MATERIALS[inputs['nose_material_key']][0]}), "
              f"D_int={inputs['inner_diameter']:g} m, wall={inputs['thickness']:g} m")
        print(f"Height: total={inputs['total_height']:g} m, nose={inputs['nose_height']:g} m, "
              f"tube={inputs['total_height'] - inputs['nose_height']:g} m")
        print(f"Tube: mass={tube.mass:.6g} kg, J={tube.J:.6g} kg·m²")
        print(f"Nose: mass={nose.mass:.6g} kg, J={nose.J:.6g} kg·m²")
        print(f"Chassis: mass={chassis.mass:.6g} kg, J={chassis.J:.6g} kg·m², "
              f"CM={chassis.center_of_mass:.6g} m")
        fin = config["fin"]
        fins = config["fins"]
        fin_inputs = config["fin_inputs"]
        fin_material = FIN_MATERIALS[fin_inputs["material_key"]][0]
        print(f"Fins: {fin_material}, root={fin_inputs['root_chord'] * 1000:g} mm, "
              f"tip={fin_inputs['tip_chord'] * 1000:g} mm, sweep={fin_inputs['sweep'] * 1000:g} mm, "
              f"span={fin_inputs['span'] * 1000:g} mm, thickness={fin_inputs['thickness'] * 1000:g} mm, "
              f"bottom from tip={fin_inputs['bottom_from_tip'] * 1000:g} mm")
        print(f"Fin: mass={fin.mass:.6g} kg, J={fin.J:.6g} kg·m² | "
              f"{fin_inputs['count']} fins: mass={fins.mass:.6g} kg, J={fins.J:.6g} kg·m²")
        self.show_components(config["extra_components"])
        print(f"Rocket: mass={rocket.mass:.6g} kg, J={rocket.J:.6g} kg·m², "
              f"CM={rocket.center_of_mass:.6g} m, available diameter={config['diameter']:g} m")
        print(f"Wheel: solid disk, {material}, rho={density:g} kg/m³")
        print(f"Wheel thickness: {config['wheel_height']:g} m")
        print(
            f"Conditions: omega0={conditions.angular_velocity * 180 / pi:g} deg/s, "
            f"alpha0={conditions.angular_acceleration * 180 / pi:g} deg/s², "
            f"tr={conditions.response_time:g} s, dt={conditions.dt:g} s"
        )
        print(f"Motor response: {conditions.motor_profile}, time parameter={conditions.motor_time:g} s")
        print("[1] Chassis  [2] Fins  [3] Wheel  [4] Conditions  [r] Run  [b] Back  [0] Exit")
        while True:
            action = self.read_text("Action", allow_back_action=True).lower()
            if action == "r":
                action = "run"
            if action == "q":
                action = "0"
            if action in ("1", "2", "3", "4", "run", "back", "0"):
                return action
            print("Unknown action.")

    def confirm_exit(self) -> bool:
        return input("Exit? [y/N]: ").strip().lower() in ("y", "yes")

    def wait_for_enter(self) -> None:
        input("\nPress Enter to return to the review...")

    def show_error(self, prefix: str, error: Exception) -> None:
        print(f"{prefix}: {translate_error(error)}")

    def show_program_ended(self) -> None:
        print("\nProgram ended.")
