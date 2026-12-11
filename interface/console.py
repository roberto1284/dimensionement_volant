"""Console-only input, navigation, and result display for the sizing model."""

from math import isfinite, pi
from typing import Any, Callable

from physics.dynamics import (
    calculate_control_angular_acceleration,
    calculate_mechanical_power,
    calculate_rocket_net_torque,
    calculate_wheel_angular_acceleration,
)
from physics.mass_properties import ROCKET_MATERIAL_DENSITIES
from physics.models import ReactionWheel, RollConditions, RollSizing, Rocket
from physics.reaction_wheel import build_reaction_wheel
from physics.rocket import build_rocket_from_components, build_rocket_from_hollow_cylinder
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
ANGULAR_UNITS = {
    "1": ("deg/s", "deg/s²", pi / 180),
    "2": ("rev/s", "rev/s²", 2 * pi),
}
ANGULAR_UNIT_OPTIONS = {
    "1": "Degrees per second (deg/s)",
    "2": "Revolutions per second (rev/s)",
}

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
            "SI units internally. Angular speeds use deg/s or rev/s. "
            "Type back to return to the previous prompt or menu; Enter keeps the previous value."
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
            if value.lower() == "back":
                if allow_back_action:
                    return "back"
                raise Back
            if not value and default is not None:
                return default
            if value:
                return value
            print("Enter a value or type back.")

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
        """Add, edit or remove components; ok validates the current assembly."""
        while True:
            self.show_components(components)
            print("\n[1] Add  [2] Edit  [3] Delete  [ok] Continue  [back] Previous prompt")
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
                elif action == "ok":
                    rocket = build_rocket_from_components(components)
                    if rocket.J <= 0:
                        print("Total J must be positive.")
                        continue
                    return
                else:
                    print("Unknown action.")
            except Back:
                # Back during an operation returns to the component list.
                continue
            except ValueError as error:
                print(f"Error: {translate_error(error)}")

    def configure_rocket(self, config: dict) -> None:
        """Collect either shell or component data for the rocket model."""
        mode_options = {
            "1": "Whole rocket (hollow cylinder)",
            "2": "Component by component",
        }
        while True:
            print("\n=== 1. ROCKET ===")
            mode = self.choose("Definition mode", mode_options, config.get("rocket_mode"))
            try:
                if mode == "1":
                    old = config.get("simplified", {})
                    values = self._read_form([
                        (
                            "inner_diameter",
                            lambda current, _: self.read_float(
                                "Inner diameter [m]",
                                current if current is not None else old.get("inner_diameter"),
                                strictly_positive=True,
                            ),
                        ),
                        (
                            "thickness",
                            lambda current, _: self.read_float(
                                "Radial wall thickness [m]",
                                current if current is not None else old.get("thickness"),
                                strictly_positive=True,
                            ),
                        ),
                        (
                            "height",
                            lambda current, _: self.read_float(
                                "Cylinder height [m]",
                                current if current is not None else old.get("height"),
                                strictly_positive=True,
                            ),
                        ),
                        (
                            "material_key",
                            lambda current, _: self.choose(
                                "Wall material",
                                {
                                    key: (
                                        f"{ROCKET_MATERIAL_LABELS[value]} "
                                        f"({ROCKET_MATERIAL_DENSITIES[value]:g} kg/m³)"
                                    )
                                    for key, value in ROCKET_MATERIALS.items()
                                },
                                current if current is not None else old.get("material_key"),
                            ),
                        ),
                    ])
                    inner_diameter = values["inner_diameter"]
                    thickness = values["thickness"]
                    height = values["height"]
                    material_key = values["material_key"]
                    material = ROCKET_MATERIALS[material_key]
                    rocket = build_rocket_from_hollow_cylinder(
                        inner_diameter, thickness, material, height
                    )
                    diameter = inner_diameter
                    components = {
                        "rocket": {
                            "mass": rocket.mass,
                            "position": rocket.center_of_mass,
                            "J": rocket.J,
                        }
                    }
                    config["simplified"] = {
                        "inner_diameter": inner_diameter,
                        "thickness": thickness,
                        "height": height,
                        "material_key": material_key,
                    }
                    print(f"Outer diameter: {inner_diameter + 2 * thickness:g} m")
                    print("Model: cylindrical shell only; internal components are not included.")
                else:
                    diameter = self.read_float(
                        "Available diameter [m]",
                        config.get("component_diameter", config.get("diameter")),
                        strictly_positive=True,
                    )
                    # Preserve component data independently; incomplete edits are not committed.
                    components = dict(config.get("component_sets", {}).get(mode, {}))
                    print("Include the shell and all fixed components; exclude the wheel rotor.")
                    while True:
                        try:
                            self.edit_components(components)
                            break
                        except Back:
                            # The component menu's back command returns to the diameter prompt.
                            diameter = self.read_float(
                                "Available diameter [m]",
                                diameter,
                                strictly_positive=True,
                            )
                    rocket = build_rocket_from_components(components)
                    config.setdefault("component_sets", {})[mode] = components
                    config["component_diameter"] = diameter

                config.update(
                    rocket_mode=mode,
                    diameter=diameter,
                    internal_components=components,
                    rocket=rocket,
                )
                print(
                    f"\nTotal mass: {rocket.mass:.8g} kg | J: {rocket.J:.8g} kg·m² | "
                    f"CM: {rocket.center_of_mass:.8g} m"
                )
                return
            except Back:
                # Back from the first field returns to the definition-mode menu.
                continue

    def configure_wheel(self, config: dict) -> None:
        print("\n=== 2. REACTION WHEEL ===")
        print(f"Wheel diameter (no clearance): {config['diameter']:g} m")
        print("Maximum wheel speed relative to the rocket.")

        last_speed_si = config.get("max_wheel_angular_velocity")

        def read_maximum_speed(current: Any, values: dict[str, Any]) -> float:
            nonlocal last_speed_si
            unit = values["speed_unit"]
            label, _, factor = ANGULAR_UNITS[unit]
            default = last_speed_si / factor if last_speed_si is not None else current
            speed = self.read_float(
                f"Maximum speed [{label}]",
                default,
                strictly_positive=True,
            )
            last_speed_si = speed * factor
            return speed

        values = self._read_form([
            (
                "model_key",
                lambda current, _: self.choose(
                    "Model",
                    {"1": "Solid disk"},
                    current if current is not None else config.get("model_key"),
                ),
            ),
            (
                "material_key",
                lambda current, _: self.choose(
                    "Material",
                    {
                        key: f"{name} ({density:g} kg/m³)"
                        for key, (name, density) in MATERIALS.items()
                    },
                    current if current is not None else config.get("material_key"),
                ),
            ),
            (
                "speed_unit",
                lambda current, _: self.choose(
                    "Unit",
                    ANGULAR_UNIT_OPTIONS,
                    current if current is not None else config.get("speed_unit", "1"),
                ),
            ),
            ("maximum_speed", read_maximum_speed),
        ])
        _, _, factor = ANGULAR_UNITS[values["speed_unit"]]
        config.update(
            model_key=values["model_key"],
            material_key=values["material_key"],
            speed_unit=values["speed_unit"],
            max_wheel_angular_velocity=values["maximum_speed"] * factor,
        )

    def configure_conditions(self, config: dict) -> None:
        print("\n=== 3. INITIAL CONDITIONS ===")
        print("Enter signed velocity and acceleration; acceleration refers to the rocket without the rotor.")
        old = config.get("conditions")
        last_velocity_si = old.angular_velocity if old else None
        last_acceleration_si = old.angular_acceleration if old else None

        def read_angular_velocity(current: Any, values: dict[str, Any]) -> float:
            nonlocal last_velocity_si
            factor = ANGULAR_UNITS[values["unit"]][2]
            default = last_velocity_si / factor if last_velocity_si is not None else current
            velocity = self.read_float(f"Initial angular velocity [{ANGULAR_UNITS[values['unit']][0]}]", default)
            last_velocity_si = velocity * factor
            return velocity

        def read_angular_acceleration(current: Any, values: dict[str, Any]) -> float:
            nonlocal last_acceleration_si
            factor = ANGULAR_UNITS[values["unit"]][2]
            default = last_acceleration_si / factor if last_acceleration_si is not None else current
            acceleration = self.read_float(
                f"Initial angular acceleration [{ANGULAR_UNITS[values['unit']][1]}]",
                default,
            )
            last_acceleration_si = acceleration * factor
            return acceleration

        values = self._read_form([
            (
                "unit",
                lambda current, _: self.choose(
                    "Angular unit",
                    ANGULAR_UNIT_OPTIONS,
                    current if current is not None else config.get("conditions_unit", "1"),
                ),
            ),
            ("angular_velocity", read_angular_velocity),
            ("angular_acceleration", read_angular_acceleration),
            (
                "response_time",
                lambda current, _: self.read_float(
                    "Response time [s]",
                    current if current is not None else (old.response_time if old else None),
                    strictly_positive=True,
                ),
            ),
            (
                "dt",
                lambda current, _: self.read_float(
                    "Time step dt [s]",
                    current if current is not None else (old.dt if old else None),
                    strictly_positive=True,
                ),
            ),
        ])
        factor = ANGULAR_UNITS[values["unit"]][2]
        config["conditions"] = RollConditions(
            angular_velocity=values["angular_velocity"] * factor,
            angular_acceleration=values["angular_acceleration"] * factor,
            response_time=values["response_time"],
            dt=values["dt"],
        )
        config["conditions_unit"] = values["unit"]

    def run(self, config: dict) -> None:
        """Use the physical model and display its results."""
        rocket = config["rocket"]
        conditions = config["conditions"]
        material, density = MATERIALS[config["material_key"]]
        sizing = calculate_roll_sizing(
            rocket=rocket,
            conditions=conditions,
            max_wheel_angular_velocity=config["max_wheel_angular_velocity"],
        )
        if not isfinite(sizing.minimum_J) or sizing.minimum_J <= 0:
            print("No positive minimum inertia for these conditions.")
            print("No disk with zero or negative dimensions will be generated.")
            return
        wheel = build_reaction_wheel(
            model=MODELS[config["model_key"]],
            inertia=sizing.minimum_J,
            diameter=config["diameter"],
            density=density,
        )
        if not all(isfinite(value) and value > 0 for value in (wheel.diameter, wheel.height, wheel.mass, wheel.J)):
            raise ValueError("The model did not produce finite, positive dimensions.")

        print("\n=== SIZING RESULTS ===")
        print("Model                     : Solid disk")
        print(f"Material                  : {material}")
        print(f"Density                   : {wheel.density:g} kg/m³")
        print(f"Diameter                  : {wheel.diameter:.8g} m ({wheel.diameter * 100:.8g} cm)")
        print(f"Axial thickness           : {wheel.height:.8g} m ({wheel.height * 100:.8g} cm)")
        print(f"Wheel mass                : {wheel.mass:.8g} kg")
        print(f"Wheel J                   : {wheel.J:.8g} kg·m²")
        print(f"Estimated external torque : {sizing.external_torque:.8g} N·m")
        print(f"Required motor torque     : {sizing.motor_torque:.8g} N·m")
        print("Ideal result; mechanical strength and feasibility have not been verified.")

        # Prevent an accidental tiny dt from allocating an enormous list.
        if conditions.response_time / conditions.dt > 1_000_000:
            print("Simulation skipped: more than one million steps. Increase dt.")
            return
        states = simulate_roll(sizing, wheel)
        print("\n=== TIME SIMULATION ===")
        rocket_acceleration_deg = calculate_control_angular_acceleration(
            conditions.angular_velocity,
            conditions.response_time,
        ) * 180 / pi
        print(
            f"{'t [s]':>13} {'Rocket speed [deg/s]':>23} "
            f"{'Rocket accel. [deg/s²]':>26} "
            f"{'Torque [N·m]':>16} {'Power [W]':>14}"
        )
        # Display a compact selection; the model still calculates all time steps.
        stride = max(1, (len(states) - 1 + 9) // 10)
        indices = sorted(set(range(0, len(states), stride)) | {len(states) - 1})
        for index in indices:
            state = states[index]
            print(
                f"{state.time:13.6g} "
                f"{state.rocket_angular_velocity * 180 / pi:23.8g} "
                f"{rocket_acceleration_deg:26.8g} "
                f"{sizing.motor_torque:16.8g} "
                f"{calculate_mechanical_power(sizing.motor_torque, state.wheel_relative_angular_velocity):14.8g}"
            )
        print(f"{len(states)} states calculated; torque in N·m, power in W.")
        self.plot_simulation(states, rocket, wheel, sizing, conditions)

    def plot_simulation(
        self,
        states: list,
        rocket: Rocket,
        wheel: ReactionWheel,
        sizing: RollSizing,
        conditions: RollConditions,
    ) -> None:
        """Plot speed, acceleration, and torque before and after t=0."""
        try:
            import matplotlib.pyplot as plt
        except ImportError:
            print("Plot unavailable. Install matplotlib to display the simulation plot.")
            return

        pre_times = [
            -conditions.response_time * fraction
            for fraction in (0.20, 0.15, 0.10, 0.05)
        ]
        times = [state.time for state in states]
        rocket_speeds = [state.rocket_angular_velocity * 180 / pi for state in states]
        wheel_speeds = [state.wheel_absolute_angular_velocity / (2 * pi) for state in states]
        rocket_acceleration_deg = calculate_control_angular_acceleration(
            conditions.angular_velocity,
            conditions.response_time,
        ) * 180 / pi
        wheel_acceleration_deg = calculate_wheel_angular_acceleration(
            sizing.motor_torque,
            wheel.J,
        ) * 180 / pi
        rocket_torque = calculate_rocket_net_torque(
            sizing.external_torque,
            sizing.motor_torque,
        )
        rocket_color = "tab:blue"
        wheel_color = "tab:green"

        figure, axes = plt.subplots(3, 1, sharex=True, figsize=(10, 11))
        speed_axis, acceleration_axis, torque_axis = axes
        wheel_speed_axis = speed_axis.twinx()
        speed_axis.plot(
            times,
            rocket_speeds,
            color=rocket_color,
            label="Rocket [deg/s]",
        )
        wheel_speed_axis.plot(
            times,
            wheel_speeds,
            color=wheel_color,
            label="Wheel absolute [rev/s]",
        )
        speed_axis.plot(
            pre_times + [0.0],
            [conditions.angular_velocity * 180 / pi] * (len(pre_times) + 1),
            linestyle="--",
            marker="o",
            markersize=3,
            color=rocket_color,
            label="Before t=0",
        )
        wheel_speed_axis.plot(
            pre_times + [0.0],
            [conditions.angular_velocity / (2 * pi)] * (len(pre_times) + 1),
            linestyle="--",
            marker="o",
            markersize=3,
            color=wheel_color,
        )

        acceleration_axis.plot(
            times,
            [rocket_acceleration_deg] * len(times),
            color=rocket_color,
            label="Rocket [deg/s²]",
        )
        acceleration_axis.plot(
            times,
            [wheel_acceleration_deg] * len(times),
            color=wheel_color,
            label="Wheel [deg/s²]",
        )
        acceleration_axis.plot(
            pre_times + [0.0],
            [conditions.angular_acceleration * 180 / pi] * (len(pre_times) + 1),
            linestyle="--",
            marker="o",
            markersize=3,
            color=rocket_color,
            label="Before t=0",
        )
        acceleration_axis.plot(
            pre_times + [0.0],
            [0.0] * (len(pre_times) + 1),
            linestyle="--",
            marker="o",
            markersize=3,
            color=wheel_color,
        )

        torque_axis.plot(
            times,
            [rocket_torque] * len(times),
            color=rocket_color,
            label="Rocket net torque [N·m]",
        )
        torque_axis.plot(
            times,
            [sizing.motor_torque] * len(times),
            color=wheel_color,
            label="Wheel motor torque [N·m]",
        )
        torque_axis.plot(
            pre_times + [0.0],
            [sizing.external_torque] * (len(pre_times) + 1),
            linestyle="--",
            marker="o",
            markersize=3,
            color=rocket_color,
            label="Before t=0",
        )
        torque_axis.plot(
            pre_times + [0.0],
            [0.0] * (len(pre_times) + 1),
            linestyle="--",
            marker="o",
            markersize=3,
            color=wheel_color,
        )

        for axis in axes:
            axis.axvline(0, color="gray", linewidth=0.8, alpha=0.7)
            axis.grid(True, alpha=0.3)
        speed_axis.set_ylabel("Rocket speed [deg/s]", color=rocket_color)
        wheel_speed_axis.set_ylabel("Wheel speed [rev/s]", color=wheel_color)
        acceleration_axis.set_ylabel("Angular acceleration [deg/s²]")
        torque_axis.set_ylabel("Torque [N·m]")
        torque_axis.set_xlabel("Time [s]")
        speed_handles, speed_labels = speed_axis.get_legend_handles_labels()
        wheel_handles, wheel_labels = wheel_speed_axis.get_legend_handles_labels()
        speed_axis.legend(speed_handles + wheel_handles, speed_labels + wheel_labels, loc="best")
        acceleration_axis.legend(loc="best")
        torque_axis.legend(loc="best")
        figure.suptitle("Reaction wheel simulation")
        figure.tight_layout()
        plt.show()

    def review(self, config: dict) -> str:
        rocket = config["rocket"]
        conditions = config["conditions"]
        material, density = MATERIALS[config["material_key"]]
        print("\n=== 4. REVIEW ===")
        self.show_components(config["internal_components"])
        if config["rocket_mode"] == "1":
            shell = config["simplified"]
            shell_material = ROCKET_MATERIALS[shell["material_key"]]
            print(
                f"Hollow cylinder: {ROCKET_MATERIAL_LABELS[shell_material]}, "
                f"D_int={shell['inner_diameter']:g} m, e={shell['thickness']:g} m, H={shell['height']:g} m"
            )
        print(
            f"Rocket: mass={rocket.mass:g} kg, J={rocket.J:g} kg·m², "
            f"CM={rocket.center_of_mass:g} m, available diameter={config['diameter']:g} m"
        )
        print(f"Wheel: solid disk, {material}, rho={density:g} kg/m³")
        speed_label, _, speed_factor = ANGULAR_UNITS[config["speed_unit"]]
        label, acceleration_label, factor = ANGULAR_UNITS[config["conditions_unit"]]
        print(
            f"Maximum relative speed: "
            f"{config['max_wheel_angular_velocity'] / speed_factor:g} {speed_label}"
        )
        print(
            f"Conditions: omega0={conditions.angular_velocity / factor:g} {label}, "
            f"alpha0={conditions.angular_acceleration / factor:g} {acceleration_label}, "
            f"tr={conditions.response_time:g} s, dt={conditions.dt:g} s"
        )
        print("[1] Rocket  [2] Wheel  [3] Conditions  [run] Run  [back] Previous section  [0] Exit")
        while True:
            action = self.read_text("Action", allow_back_action=True).lower()
            if action in ("1", "2", "3", "run", "back", "0"):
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
