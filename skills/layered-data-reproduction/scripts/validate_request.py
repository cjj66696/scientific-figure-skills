#!/usr/bin/env python3
"""Validate a user-selected layered reproduction request without changing files."""
import argparse
import json
from pathlib import Path


STANDARD_LAYERS = {"raw_to_features", "features_to_statistics", "statistics_to_figures"}
MODES = {"existing", "isolated", "portable", "custom"}
DEPENDENCIES = {"requirements_file", "lock_file", "existing_interpreter", "delegated"}
NETWORK = {"online", "offline", "not_needed"}


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_request(spec):
    errors = []
    if not isinstance(spec, dict):
        return ["Request must be a JSON object."]

    layers = spec.get("layers")
    if not isinstance(layers, list) or not layers or not all(nonempty_text(item) for item in layers):
        errors.append("layers must name the user-selected start/end layers.")
    else:
        if len(set(layers)) != len(layers):
            errors.append("layers contains duplicate entries.")
        boundaries = spec.get("layer_boundaries", {})
        for layer in layers:
            if layer not in STANDARD_LAYERS:
                if not isinstance(boundaries, dict) or not nonempty_text(boundaries.get(layer)):
                    errors.append(f"Custom layer {layer!r} needs a layer_boundaries description.")

    if not nonempty_text(spec.get("input_boundary")):
        errors.append("input_boundary must state the starting data and fixed upstream artifacts.")

    environment = spec.get("environment")
    if not isinstance(environment, dict):
        errors.append("environment must record the user's dependency/environment selection.")
        return errors

    mode = environment.get("mode")
    if not nonempty_text(mode) or mode not in MODES:
        errors.append("environment.mode must be existing, isolated, portable, or custom.")

    dependency = environment.get("dependency_source")
    if not isinstance(dependency, dict):
        errors.append("environment.dependency_source must identify the dependency basis.")
    else:
        if not nonempty_text(dependency.get("kind")) or dependency["kind"] not in DEPENDENCIES:
            errors.append("dependency_source.kind must identify a requirements file, lock, interpreter, or explicit delegation.")
        if not nonempty_text(dependency.get("value")):
            errors.append("dependency_source.value must provide the file/interpreter or delegated selection basis.")

    network = environment.get("network")
    if not nonempty_text(network) or network not in NETWORK:
        errors.append("environment.network must be online, offline, or not_needed.")

    if mode == "portable":
        for field in ("platform", "architecture"):
            if not nonempty_text(environment.get(field)):
                errors.append(f"Portable packaging requires a target {field}.")
        if not isinstance(environment.get("include_runtime"), bool):
            errors.append("Portable packaging must explicitly select include_runtime as true or false.")
        if network == "offline" and not isinstance(environment.get("include_wheels"), bool):
            errors.append("Offline portable packaging must explicitly select include_wheels as true or false.")

    if mode == "custom" and not nonempty_text(environment.get("description")):
        errors.append("A custom environment needs a description.")

    export = spec.get("figure_export")
    if export is not None:
        if not isinstance(export, dict):
            errors.append("figure_export must be an object.")
        else:
            formats = export.get("formats")
            if not isinstance(formats, list) or not formats or not all(
                    isinstance(value, str) and value in {"svg", "png", "pdf"} for value in formats):
                errors.append("figure_export.formats must select one or more of svg, png, pdf.")
            dpi = export.get("dpi")
            if not isinstance(dpi, int) or isinstance(dpi, bool) or dpi <= 0:
                errors.append("figure_export.dpi must be a positive integer.")
    return errors


def unique(pairs):
    result = dict(pairs)
    if len(pairs) != len(result):
        raise ValueError("Duplicate JSON key")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path, help="JSON request specification")
    args = parser.parse_args()
    try:
        spec = json.loads(args.request.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    except (OSError, ValueError) as error:
        print(json.dumps({"valid": False, "errors": [str(error)]}, ensure_ascii=False, indent=2))
        return 2
    errors = validate_request(spec)
    print(json.dumps({"valid": not errors, "errors": errors}, ensure_ascii=False, indent=2))
    return 2 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
