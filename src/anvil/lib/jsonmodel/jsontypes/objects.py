"""Generic JSON object shape markers (`Wrapped`, `Keyed`, `Merged`, `Payload`, `Pairs`)."""

from dataclasses import dataclass
from typing import Any

from .base import Encoded, JsonType, _object_schema
from .constraints import Unique

__all__ = [
    "IdentifierObject",
    "Keyed",
    "Merged",
    "Pairs",
    "Payload",
    "Wrapped",
]

# region Functions


def _pairs(pairs: Any) -> dict[str, Any]:
    return {
        str(getattr(key, "identifier", key)): getattr(item, "identifier", item)
        for key, item in pairs
    }


def _pairs_schema(inner: dict[str, Any]) -> dict[str, Any]:
    pair = inner.get("items", {}).get("prefixItems", [{}, {}])
    return {"type": "object", "additionalProperties": pair[1]}


# endregion

# region Classes


@dataclass(frozen=True, slots=True)
class Keyed(JsonType):
    """A list of parts as one object keyed by each part's `attribute`. Two parts with the same
    key are refused.

    Args:
        attribute (str): The attribute written as the key.
    """

    attribute: str

    def validate(self, name: str, value: Any) -> None:
        Unique(self.attribute).validate(name, value)

    def encode(self, value: Any) -> Any:
        return {str(getattr(item, self.attribute)): item for item in value}

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return {"type": "object", "additionalProperties": inner.get("items", {})}


@dataclass(frozen=True, slots=True)
class Wrapped(JsonType):
    """The value as `{key: value}`.

    Args:
        key (str): The key.
    """

    key: str

    def encode(self, value: Any) -> Any:
        return {self.key: value}

    def decode(self, data: Any) -> Any:
        if not isinstance(data, dict) or set(data) != {self.key}:
            raise TypeError(f"Expected an object with only '{self.key}'.")
        return data[self.key]

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return _object_schema({self.key: inner})


class _Merged(JsonType):
    """Components as one object keyed by each component's identifier. Two components with
    the same identifier are refused."""

    def validate(self, name: str, value: Any) -> None:
        Unique("identifier").validate(name, value)

    def encode(self, value: Any) -> Any:
        payload: dict[str, Any] = {}
        for component in value:
            payload.update(component.__json__())
        return payload

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return {"type": "object"}


# endregion

# region Markers

IdentifierObject = Wrapped("identifier")
Merged = _Merged()

Pairs = Encoded(_pairs, _pairs_schema)
"""`(key, value)` pairs as one object. A key or value with an `identifier`, such as an
`Entity`, is written as that identifier; a key as text, a value as it is."""

Payload = Encoded(lambda group: group.__payload__(), {"type": "object"})
"""A `ComponentGroup` as the object of its components."""

# endregion
