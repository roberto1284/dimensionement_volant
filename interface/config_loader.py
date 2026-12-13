"""Load and save independent defaults for the rocket chassis and wheel."""

import json
import os
import tempfile
from math import isfinite
from pathlib import Path

from physics.rocket import build_rocket_chassis


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "default_config.json"
ROCKET_MATERIALS = {"aluminum": ("1", "Alu"), "carbon_fiber": ("2", "carbon_fiber")}
WHEEL_MATERIALS = {"aluminum": "1", "pla": "2"}
NOSE_SHAPES = {"ogive": "1", "parabolic": "2"}
NOSE_MATERIALS = {"aluminum": ("1", "Alu"), "pla": ("2", "PLA")}
FIN_MATERIALS = {"aluminum": "1", "birch_plywood": "2"}


def read_defaults(path: Path = DEFAULT_CONFIG_PATH) -> dict:
    """Read the defaults file without applying simulation conditions."""
    try:
        with path.open(encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, dict):
            raise ValueError("The defaults file must contain a JSON object.")
        return data
    except (OSError, ValueError) as error:
        raise ValueError(f"Cannot read defaults from {path}: {error}") from error


def load_chassis_default(path: Path = DEFAULT_CONFIG_PATH) -> dict:
    """Load and validate the input dimensions and shape of the chassis."""
    try:
        data = read_defaults(path)["rocket"]
        material_key, material = ROCKET_MATERIALS[data["material"]]
        nose_missing = "nose_material" not in data
        nose_material_key, nose_material = NOSE_MATERIALS[data.get("nose_material", "aluminum")]
        nose_key = NOSE_SHAPES[data["nose_shape"]]
        values = {
            "inner_diameter": float(data["inner_diameter_m"]),
            "thickness": float(data["wall_thickness_m"]),
            "total_height": float(data["total_height_m"]),
            "nose_height": float(data["nose_height_m"]),
            "nose_key": nose_key,
            "material_key": material_key,
            "nose_material_key": nose_material_key,
        }
        build_rocket_chassis(values["inner_diameter"], values["thickness"], material,
                             values["total_height"], values["nose_height"], data["nose_shape"], nose_material)
        if nose_missing:
            print("Chassis default has no nose material; using aluminum until saved.")
        return values
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"Chassis default is unavailable: {error}") from error


def load_wheel_default(path: Path = DEFAULT_CONFIG_PATH) -> dict:
    """Load a solid disk or an annulus; the solid disk uses the chassis diameter."""
    try:
        data = read_defaults(path)["wheel"]
        if data["model"] not in ("solid_disk", "annulus"):
            raise ValueError("Unsupported wheel model.")
        height = float(data["thickness_m"])
        if not isfinite(height) or height <= 0:
            raise ValueError("Wheel thickness must be finite and positive.")
        values = {"model_key": "1" if data["model"] == "solid_disk" else "2",
                  "material_key": WHEEL_MATERIALS[data["material"]], "wheel_height": height}
        if data["model"] == "annulus":
            inner = float(data["inner_radius_m"])
            outer = float(data["outer_radius_m"])
            if not all(isfinite(value) for value in (inner, outer)) or not 0 < inner < outer:
                raise ValueError("Annulus radii must satisfy 0 < inner radius < outer radius.")
            values.update(wheel_inner_radius=inner, wheel_outer_radius=outer)
        return values
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"Wheel default is unavailable: {error}") from error


def load_fins_default(path: Path = DEFAULT_CONFIG_PATH) -> dict:
    """Load fin dimensions in metres and the position measured from the tip."""
    try:
        data = read_defaults(path)["fins"]
        count = data["count"]
        if not isinstance(count, int) or isinstance(count, bool) or count <= 0:
            raise ValueError("Fin count must be a positive integer.")
        values = {key: float(data[key + "_m"]) for key in
                  ("root_chord", "tip_chord", "sweep", "span", "thickness", "bottom_from_tip")}
        if not all(isfinite(value) for value in values.values()):
            raise ValueError("Fin dimensions must be finite.")
        if any(values[key] <= 0 for key in ("root_chord", "tip_chord", "span", "thickness")):
            raise ValueError("Fin chords, span, and thickness must be positive.")
        if values["sweep"] < 0 or values["bottom_from_tip"] < 0:
            raise ValueError("Fin sweep and position must be non-negative.")
        values.update(count=count, material_key=FIN_MATERIALS[data["material"]])
        return values
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"Fins default is unavailable: {error}") from error


def save_default_section(section: str, values: dict, path: Path = DEFAULT_CONFIG_PATH) -> None:
    """Replace one defaults section while retaining the other existing section."""
    temporary_path = None
    try:
        if section == "rocket":
            material_names = {key: name for name, (key, _) in ROCKET_MATERIALS.items()}
            shape_names = {key: name for name, key in NOSE_SHAPES.items()}
            nose_material_names = {key: name for name, (key, _) in NOSE_MATERIALS.items()}
            saved = {
                "inner_diameter_m": values["inner_diameter"],
                "wall_thickness_m": values["thickness"],
                "total_height_m": values["total_height"],
                "nose_height_m": values["nose_height"],
                "nose_shape": shape_names[values["nose_key"]],
                "material": material_names[values["material_key"]],
                "nose_material": nose_material_names[values["nose_material_key"]],
            }
        elif section == "wheel":
            material_names = {key: name for name, key in WHEEL_MATERIALS.items()}
            models = {"1": "solid_disk", "2": "annulus"}
            saved = {"model": models[values["model_key"]], "material": material_names[values["material_key"]],
                     "thickness_m": values["wheel_height"]}
            if values["model_key"] == "2":
                saved.update(inner_radius_m=values["wheel_inner_radius"],
                             outer_radius_m=values["wheel_outer_radius"])
        elif section == "fins":
            material_names = {key: name for name, key in FIN_MATERIALS.items()}
            saved = {key + "_m": values[key] for key in
                     ("root_chord", "tip_chord", "sweep", "span", "thickness", "bottom_from_tip")}
            saved.update(count=values["count"], material=material_names[values["material_key"]])
        else:
            raise ValueError("Unknown defaults section.")

        # A missing file starts with one section; invalid JSON is never overwritten.
        data = read_defaults(path) if path.exists() else {}
        data[section] = saved
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".default_config_", suffix=".tmp",
                                         delete=False) as file:
            temporary_path = Path(file.name)
            json.dump(data, file, ensure_ascii=False, indent=2, allow_nan=False)
            file.write("\n")
        os.replace(temporary_path, path)
        temporary_path = None
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise ValueError(f"Cannot save {section} default: {error}") from error
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
