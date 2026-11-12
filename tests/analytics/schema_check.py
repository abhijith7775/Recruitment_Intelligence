"""Schema checking for tests.

Uses the `jsonschema` package when it is installed (pip install jsonschema).
Otherwise falls back to a small built-in checker that covers what the analytics
contract uses: type, enum, const, required, properties, additionalProperties,
items and minimum. It is NOT a full JSON Schema implementation.
"""
import json

try:
    import jsonschema
except ImportError:  # fall back to the small checker below
    jsonschema = None

_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool,
          "null": type(None), "number": (int, float), "integer": int}


def _check(value, schema, path, errors):
    t = schema.get("type")
    if t is not None:
        names = t if isinstance(t, list) else [t]
        ok = any(isinstance(value, _TYPES[n]) and not (n in ("number", "integer")
                 and isinstance(value, bool)) for n in names)
        if not ok:
            errors.append(f"{path}: expected {names}, got {type(value).__name__}")
            return
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not in {schema['enum']}")
    if "minimum" in schema and isinstance(value, (int, float)) and value < schema["minimum"]:
        errors.append(f"{path}: below minimum {schema['minimum']}")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required '{key}'")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: unexpected property '{key}'")
        for key, sub in props.items():
            if key in value:
                _check(value[key], sub, f"{path}.{key}", errors)
        extra = schema.get("additionalProperties")
        if isinstance(extra, dict):
            for key, v in value.items():
                if key not in props:
                    _check(v, extra, f"{path}.{key}", errors)
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            _check(item, schema["items"], f"{path}[{i}]", errors)


def validation_errors(instance, schema_path):
    """Return a list of problems (empty list = valid)."""
    with open(schema_path, encoding="utf-8") as f:
        schema = json.load(f)
    if jsonschema is not None:
        v = jsonschema.Draft202012Validator(schema)
        return [e.message for e in v.iter_errors(instance)]
    errors = []
    _check(instance, schema, "$", errors)
    return errors
