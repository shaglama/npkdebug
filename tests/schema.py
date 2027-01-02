"""Whether a value fits a JSON schema, for the gates `dap` and `explain`. It knows as much of schemas as those two use."""
import re

KINDS = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "object": dict, "array": list, "null": type(None)}


def misfit(schema, value, known, where="message"):
    """What about a value doesn't fit, or None. `known`: what a `$ref` may lead to, by its last name."""
    if "$ref" in schema:
        return misfit(known[schema["$ref"].rsplit("/", 1)[1]], value, known, where)
    for part in schema.get("allOf", []):
        if wrong := misfit(part, value, known, where):
            return wrong
    if "oneOf" in schema and all(misfit(s, value, known, where) for s in schema["oneOf"]):
        return f"{where}: none of several"
    kinds = schema.get("type", [])
    kinds = [kinds] if isinstance(kinds, str) else kinds
    if kinds and not any(isinstance(value, KINDS[k]) and not (isinstance(value, bool) and k != "boolean") for k in kinds):
        return f"{where}: {value!r} isn't {' or '.join(kinds)}"
    if "enum" in schema and value not in schema["enum"]:
        return f"{where}: {value!r} isn't one of {schema['enum']}"
    if "pattern" in schema and not re.search(schema["pattern"], value):
        return f"{where}: {value!r} doesn't look like {schema['pattern']}"
    if isinstance(value, dict):
        for name in schema.get("required", []):
            if name not in value:
                return f"{where} lacks {name}"
        for name, inner in schema.get("properties", {}).items():
            if name in value and (wrong := misfit(inner, value[name], known, f"{where}.{name}")):
                return wrong
        more = schema.get("additionalProperties")
        for name in sorted(value.keys() - schema.get("properties", {}).keys()):
            if more is False:
                return f"{where} has {name}, which nobody has described"
            if isinstance(more, dict) and (wrong := misfit(more, value[name], known, f"{where}.{name}")):
                return wrong
    if isinstance(value, list) and "items" in schema:
        for i, one in enumerate(value):
            if wrong := misfit(schema["items"], one, known, f"{where}[{i}]"):
                return wrong
    return None
