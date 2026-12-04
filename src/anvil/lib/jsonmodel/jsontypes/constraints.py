"""Numeric bounds, collection constraints, ranges, and boolean switch markers."""

from dataclasses import dataclass
from typing import Any

from .base import NUMBER, Encoded, JsonType, KeptObject, _object_schema

__all__ = [
    "AtLeastOne",
    "Bounds",
    "Chance",
    "ExactMinMax",
    "ExactRangeMinMax",
    "FitToFrame",
    "Fraction",
    "InRange",
    "Kept",
    "Length",
    "MinMax",
    "NonEmpty",
    "NonNegative",
    "Ordered",
    "Positive",
    "RangeMinMax",
    "ShortTag",
    "Unique",
    "YesNo",
]

# region Functions


def _kept(value: Any) -> Any:
    if isinstance(value, bool):
        return KeptObject() if value else None
    return KeptObject(value.__json__())


def _kept_schema(inner: dict[str, Any]) -> dict[str, Any]:
    if inner.get("type") == "boolean":
        return {"type": "object", "additionalProperties": False}
    return inner


# endregion

# region Classes


@dataclass(frozen=True, slots=True)
class Bounds(JsonType):
    """A `(min, max)` pair as `{low: ..., high: ...}`, smallest first. A single number is
    written as it is, or as both ends when `exact`.

    Args:
        low (str): The key of the smaller value.
        high (str): The key of the larger value.
        exact (bool): Write a single number as both ends.
    """

    low: str
    high: str
    exact: bool = False

    def encode(self, value: Any) -> Any:
        if isinstance(value, (tuple, list)):
            return {self.low: min(value), self.high: max(value)}
        return {self.low: value, self.high: value} if self.exact else value

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        arms = inner.get("anyOf", [inner])
        single = [arm for arm in arms if arm.get("type") in ("number", "integer")]
        pairs = [arm for arm in arms if arm.get("type") == "array"]
        end = single[0] if single else NUMBER
        if pairs:
            end = pairs[0].get("prefixItems", [pairs[0].get("items", end)])[0]
        pair = _object_schema({self.low: end, self.high: end})
        if self.exact or not single:
            return pair
        return {"anyOf": [single[0], pair]}


@dataclass(frozen=True, slots=True)
class InRange(JsonType):
    """A number within the given bounds. On a tuple or list, every item.

    Args:
        minimum (float, optional): The lowest value.
        maximum (float, optional): The highest value.
        min_exclusive (bool): The minimum itself is refused.
        max_exclusive (bool): The maximum itself is refused.
    """

    minimum: float | None = None
    maximum: float | None = None
    min_exclusive: bool = False
    max_exclusive: bool = False

    def __str__(self) -> str:
        if self.maximum is None:
            return f"{'above' if self.min_exclusive else 'at least'} {self.minimum}"
        if self.minimum is None:
            return f"{'below' if self.max_exclusive else 'at most'} {self.maximum}"
        if self.min_exclusive or self.max_exclusive:
            low = "(" if self.min_exclusive else "["
            high = ")" if self.max_exclusive else "]"
            return f"in {low}{self.minimum}, {self.maximum}{high}"
        if self.minimum == self.maximum:
            return f"exactly {self.minimum}"
        return f"from {self.minimum} to {self.maximum}"

    def contains(self, number: float) -> bool:
        return (
            self.minimum is None
            or number > self.minimum
            or (number == self.minimum and not self.min_exclusive)
        ) and (
            self.maximum is None
            or number < self.maximum
            or (number == self.maximum and not self.max_exclusive)
        )

    def validate(self, name: str, value: Any) -> None:
        if isinstance(value, (tuple, list)):
            for index, item in enumerate(value):
                self.validate(f"{name}[{index}]", item)
        elif not self.contains(value):
            raise ValueError(f"'{name}' must be {self}, got {value}.")

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        if "anyOf" in inner:
            return inner | {"anyOf": [self.schema(arm) for arm in inner["anyOf"]]}
        if inner.get("type") == "array":
            if "prefixItems" in inner:
                return inner | {
                    "prefixItems": [self.schema(item) for item in inner["prefixItems"]]
                }
            return inner | {"items": self.schema(inner.get("items", NUMBER))}
        bounds: dict[str, Any] = {}
        if self.minimum is not None:
            bounds["exclusiveMinimum" if self.min_exclusive else "minimum"] = (
                self.minimum
            )
        if self.maximum is not None:
            bounds["exclusiveMaximum" if self.max_exclusive else "maximum"] = (
                self.maximum
            )
        return inner | bounds


@dataclass(frozen=True, slots=True)
class Length(JsonType):
    """A list, tuple or string with a length within the given bounds.

    Args:
        minimum (int, optional): The shortest length.
        maximum (int, optional): The longest length.
    """

    minimum: int | None = None
    maximum: int | None = None

    def validate(self, name: str, value: Any) -> None:
        bounds = InRange(self.minimum, self.maximum)
        if not bounds.contains(len(value)):
            unit = "characters" if isinstance(value, str) else "items"
            raise ValueError(f"'{name}' must have {bounds} {unit}, got {len(value)}.")

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        if "anyOf" in inner:
            return inner | {"anyOf": [self.schema(arm) for arm in inner["anyOf"]]}
        text = inner.get("type") == "string"
        limits = {
            "minLength" if text else "minItems": self.minimum,
            "maxLength" if text else "maxItems": self.maximum,
        }
        return inner | {
            key: limit for key, limit in limits.items() if limit is not None
        }


@dataclass(frozen=True, slots=True)
class Unique(JsonType):
    """No two items share the same `attribute`. Items with the attribute unset are skipped.

    Args:
        attribute (str): The attribute compared.
    """

    attribute: str

    def validate(self, name: str, value: Any) -> None:
        seen = set()
        for item in value:
            key = getattr(item, self.attribute, None)
            if key is None:
                continue
            if key in seen:
                raise ValueError(
                    f"'{name}' has more than one item with {self.attribute} {key!r}."
                )
            seen.add(key)


class _NumeratorDenominator(JsonType):
    """A `(numerator, denominator)` pair as `{"numerator": ..., "denominator": ...}`. Other
    values, such as a number or a Molang expression, are written as they are. The denominator
    must be above 0."""

    def validate(self, name: str, value: Any) -> None:
        if isinstance(value, (tuple, list)) and value[1] <= 0:
            raise ValueError(f"'{name}' denominator must be above 0, got {value[1]}.")

    def encode(self, value: Any) -> Any:
        if isinstance(value, (tuple, list)):
            return {"numerator": value[0], "denominator": value[1]}
        return value

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        fraction = _object_schema(
            {
                "numerator": {"type": "integer"},
                "denominator": {"type": "integer", "exclusiveMinimum": 0},
            }
        )
        arms = [
            fraction if arm.get("type") == "array" else arm
            for arm in inner.get("anyOf", [inner])
        ]
        return arms[0] if len(arms) == 1 else {"anyOf": arms}


class _OrderedPair(JsonType):
    """A `(min, max)` pair with min not above max."""

    def validate(self, name: str, value: Any) -> None:
        if value[0] > value[1]:
            raise ValueError(f"'{name}' minimum must not be greater than its maximum.")


# endregion

# region Markers

AtLeastOne = InRange(minimum=1)
Chance = InRange(0, 1)
NonNegative = InRange(minimum=0)
Positive = InRange(minimum=0, min_exclusive=True)

NonEmpty = Length(minimum=1)
ShortTag = Length(maximum=64)

ExactMinMax = Bounds("min", "max", exact=True)
"""A range as `min`/`max`, a single number as both ends."""
ExactRangeMinMax = Bounds("range_min", "range_max", exact=True)
"""A range as `range_min`/`range_max`, a single number as both ends."""
Fraction = _NumeratorDenominator()
"""A `(numerator, denominator)` pair as `{"numerator": ..., "denominator": ...}` with
denominator above 0."""
MinMax = Bounds("min", "max")
Ordered = _OrderedPair()
"""A `(min, max)` pair with min not above max."""
RangeMinMax = Bounds("range_min", "range_max")

FitToFrame = Encoded(
    lambda value: KeptObject() if value else False,
    {"anyOf": [{"type": "object", "additionalProperties": False}, {"const": False}]},
)
"""True as `{}`, the way Blockbench writes it; False as `false`."""

Kept = Encoded(_kept, _kept_schema)
"""Written even when empty: a part with no options as `{}`, a switch as `{}` when True and
left out when False."""

YesNo = Encoded(lambda value: "yes" if value else "no", {"enum": ["yes", "no"]})
"""True as `"yes"`, False as `"no"`."""

# endregion
