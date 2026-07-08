"""Agent-output JSON Schema validation.

Pure-python structural validator (no external deps) implementing the subset
of JSON Schema used by data/public/output_schema.json: type, enum, required,
additionalProperties, minLength, minimum/maximum, maxItems, uniqueItems.
Used identically by canonical mode, interactive mode, and validate_all.py.
"""
from .io_utils import load_output_schema

TYPE_MAP = {"object": dict, "array": list, "string": str,
            "integer": int, "boolean": bool, "null": type(None)}


def check(value, subschema, path="$"):
    """Return a list of human-readable error strings; empty means valid."""
    errs = []
    t = subschema.get("type")
    if t:
        types = t if isinstance(t, list) else [t]
        ok = False
        for tt in types:
            py = TYPE_MAP.get(tt)
            if py is bool:
                ok = ok or isinstance(value, bool)
            elif py is int:
                ok = ok or (isinstance(value, int) and not isinstance(value, bool))
            elif py:
                ok = ok or isinstance(value, py)
        if not ok:
            return [f"{path}: expected type {t}, got {type(value).__name__}"]
    if "enum" in subschema and value not in subschema["enum"]:
        errs.append(f"{path}: value {value!r} not in enum")
    if isinstance(value, str) and "minLength" in subschema \
            and len(value) < subschema["minLength"]:
        errs.append(f"{path}: shorter than minLength {subschema['minLength']}")
    if isinstance(value, int) and not isinstance(value, bool):
        if "minimum" in subschema and value < subschema["minimum"]:
            errs.append(f"{path}: below minimum")
        if "maximum" in subschema and value > subschema["maximum"]:
            errs.append(f"{path}: above maximum")
    if isinstance(value, dict):
        props = subschema.get("properties", {})
        for req in subschema.get("required", []):
            if req not in value:
                errs.append(f"{path}: missing required field '{req}'")
        if subschema.get("additionalProperties") is False:
            for k in value:
                if k not in props:
                    errs.append(f"{path}: unexpected field '{k}'")
        for k, v in value.items():
            if k in props:
                errs.extend(check(v, props[k], f"{path}.{k}"))
    if isinstance(value, list):
        if "maxItems" in subschema and len(value) > subschema["maxItems"]:
            errs.append(f"{path}: more than {subschema['maxItems']} items")
        if subschema.get("uniqueItems"):
            seen = []
            for v in value:
                if v in seen:
                    errs.append(f"{path}: duplicate item {v!r}")
                seen.append(v)
        item_schema = subschema.get("items")
        if item_schema:
            for i, v in enumerate(value):
                errs.extend(check(v, item_schema, f"{path}[{i}]"))
    return errs


def validate_action(action, schema=None):
    """Validate one agent output row against output_schema.json."""
    schema = schema or load_output_schema()
    return check(action, schema)
