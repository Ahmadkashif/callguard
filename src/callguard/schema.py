"""The plain checks: does the tool exist, are the needed fields there, do the values have the right type?"""
from __future__ import annotations

KINDS = {"dict": "object", "float": "number", "tuple": "array", "list": "array", "str": "string", "int": "integer", "bool": "boolean", "double": "number", "long": "integer"}


def norm(name: str) -> str:
    """Many model services do not allow dots in tool names and swap them for underscores."""
    return str(name).replace(".", "_")


def shape(tool: dict) -> tuple[dict, list]:
    """The arguments a tool takes and the ones it needs. Accepts the common ways of writing a tool."""
    tool = tool.get("function", tool) if isinstance(tool.get("function"), dict) else tool
    p = tool.get("parameters") or tool.get("input_schema") or tool.get("inputSchema") or {}
    return p.get("properties") or {}, p.get("required") or []


def about(tool: dict) -> tuple[str, str]:
    tool = tool.get("function", tool) if isinstance(tool.get("function"), dict) else tool
    return str(tool.get("name", "")), str(tool.get("description") or "")


def _fits(value, kind: str) -> bool:
    kind = KINDS.get(kind, kind)
    if kind == "string":
        return isinstance(value, str)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == "boolean":
        return isinstance(value, bool)
    if kind == "array":
        return isinstance(value, (list, tuple))
    if kind == "object":
        return isinstance(value, dict)
    return True


def _value(where: str, value, spec: dict) -> list[str]:
    if not isinstance(spec, dict):
        return []
    kinds = spec.get("type")
    kinds = kinds if isinstance(kinds, list) else [kinds] if kinds else []
    if value is None and ("null" in kinds or spec.get("nullable") or "default" in spec and spec["default"] is None):
        return []
    if kinds and not any(_fits(value, k) for k in kinds):
        return [f"{where} should be {' or '.join(KINDS.get(k, k) for k in kinds)}, not {type(value).__name__}"]
    out = []
    if spec.get("enum") and not isinstance(value, (list, dict)) and value not in spec["enum"] and value != spec.get("default"):
        out.append(f"{where} is {value!r}, which is not one of the allowed values")
    if isinstance(value, list) and isinstance(spec.get("items"), dict):
        for i, v in enumerate(value):
            out += _value(f"{where}[{i}]", v, spec["items"])
    if isinstance(value, dict) and spec.get("properties"):
        out += _fields(where + ".", value, spec["properties"], spec.get("required") or [])
    return out


def _fields(prefix: str, given: dict, known: dict, needed: list) -> list[str]:
    out = [f"{prefix}{k} is needed and missing" for k in needed if k not in given]
    for k, v in given.items():
        out += _value(prefix + str(k), v, known[k]) if k in known else [] if prefix else [f"{k} is not a field of this tool"]
    return out


def check(name: str, args: dict, tools: list[dict]) -> list[str]:
    tool = find(name, tools)
    if tool is None:
        return [f"there is no tool called {name}"]
    if not isinstance(args, dict):
        return ["the arguments are not a set of named values"]
    return _fields("", args, *shape(tool))


def find(name: str, tools: list[dict]) -> dict | None:
    return next((t for t in tools if about(t)[0] == name), None) or next((t for t in tools if norm(about(t)[0]) == norm(name)), None)
