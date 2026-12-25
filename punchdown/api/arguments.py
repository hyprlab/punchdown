"""The arguments of an operation: what it takes, as JSON Schema, and checking
what came against it. Only as much of JSON Schema as operations.py uses. A
wrong or unknown argument is refused in words that say what would do, since
whoever reads them is often a program that tries again."""

import re

from ..validation import refuse

TYPES = {
    "string": (str, "text"),
    "integer": (int, "a whole number"),
    "boolean": (bool, "true or false"),
    "array": (list, "a list"),
    "object": (dict, "an object"),
}


def text(description: str, **more) -> dict:
    return {"type": "string", "description": description, **more}


def number(description: str, **more) -> dict:
    return {"type": "integer", "description": description, **more}


def yes_no(description: str) -> dict:
    return {"type": "boolean", "description": description}


def list_of(items: str, description: str) -> dict:
    return {"type": "array", "items": {"type": items}, "description": description}


def row_of(description: str, *names: str) -> dict:
    """A list of rows, each with these texts."""
    row = {"type": "object", "properties": {name: {"type": "string"} for name in names}}
    return {"type": "array", "items": row, "description": description}


def schema(properties: dict, required: tuple[str, ...]) -> dict:
    found = {"type": "object", "properties": properties, "additionalProperties": False}
    return found | ({"required": list(required)} if required else {})


def _fits(value, kind: str) -> bool:
    if kind == "integer":
        # True is an int to Python, but not a number to anyone else. SQLite holds 64 bits.
        return isinstance(value, int) and not isinstance(value, bool) and abs(value) < 2**63
    return isinstance(value, TYPES[kind][0])


def check(properties: dict, required: tuple[str, ...], given: dict) -> dict:
    """The arguments, or a refusal. One that is null is as good as not sent."""
    if unknown := sorted(given.keys() - properties.keys()):
        takes = ", ".join(properties) or "nothing"
        refuse(f"There is no argument called {', '.join(unknown)}. This takes {takes}.")
    found = {name: value for name, value in given.items() if value is not None}
    if missing := [name for name in required if name not in found]:
        refuse(f"{', '.join(missing)} is required.")
    for name, value in found.items():
        _check_one(name, properties[name], value)
    return found


def _check_one(name: str, wanted: dict, value) -> None:
    if not _fits(value, wanted["type"]):
        refuse(f"{name} must be {TYPES[wanted['type']][1]}.")
    if "enum" in wanted and value not in wanted["enum"]:
        refuse(f"{name} must be one of {', '.join(wanted['enum'])}.")
    if "maximum" in wanted and not wanted["minimum"] <= value <= wanted["maximum"]:
        refuse(f"{name} must be between {wanted['minimum']} and {wanted['maximum']}.")
    if wanted["type"] == "array" and not all(_fits(item, wanted["items"]["type"]) for item in value):
        refuse(f"Everything in {name} must be {TYPES[wanted['items']['type']][1]}.")


def from_address(properties: dict, sent: dict[str, str]) -> dict:
    """The same out of a URL, where everything is text."""
    return {
        name: int(value)
        if properties.get(name, {}).get("type") == "integer" and re.fullmatch(r"-?\d{1,15}", value)
        else value
        for name, value in sent.items()
    }
