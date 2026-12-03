"""Field metadata: what a `JsonObject` field's annotation cannot say on its own.

A field's annotation is the source of truth. Its type is checked on export (`float`,
`tuple[float, float]`, a part), and metadata in `Annotated` adds the rest: a bound, a JSON shape,
a schema. Metadata never replaces the type, it only constrains or formats it:

    damage: Annotated[float | tuple[float, float], MinMax] | None = json_field(default=None)

`JsonType` is the base of all metadata, and `Encoded` writes a value through a function. Every
other marker sits in a region by the work it does, its class first, then its ready-made
instances (`NonNegative`, `MinMax`, `Hex`...), each conversion function right above the marker
that uses it:

- Numbers: bounds on a number (`InRange`, `Chance`, `LightLevel`, `MetersPerSecond`).
- Lists: bounds on a list or a string (`Length`, `NonEmpty`, `Unique`).
- Ranges: `(min, max)` pairs (`Ordered`, `Bounds`, `MinMax`, `Fraction`).
- References: vanilla ids, files, blocks (`ItemId`, `AsIdentifier`, `BlockObject`).
- Objects: a value written as an object (`Wrapped`, `Keyed`, `Merged`, `Payload`, `Pairs`).
- Switches: booleans the game reads in another form (`Kept`, `FitToFrame`, `YesNo`).
- Events: `Trigger`, `EventName`.
- Names: names rewritten on export (`EffectName`, `PropertyName`, `IndexInto`, `IconTexture`).
- Colors: a color in any format, written in one (`Hex`, `AnyColor`, `RGBColor`...).
- Keyframes: values over the day (`KeyFramed`, `KeyFramedColor`).

Every one of them also describes the JSON it accepts, for `JsonObject.__schema__()`.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from functools import cache
from typing import Any, Literal

from anvil.lib.jsonmodel.types import RGB, RGB255, RGBA, RGBA255, HexRGB

NUMBER: dict[str, Any] = {"type": "number"}
STRING: dict[str, Any] = {"type": "string"}


def _object_schema(
    properties: dict[str, dict[str, Any]], optional: tuple[str, ...] = ()
) -> dict[str, Any]:
    """An object with exactly these keys, all required but the `optional` ones."""
    return {
        "type": "object",
        "properties": properties,
        "required": [key for key in properties if key not in optional],
        "additionalProperties": False,
    }


class KeptObject(dict):
    """A JSON object written even when it is empty. Anvil drops empty objects on export, but
    some keys are switches whose empty object turns a behavior on (`"remove_on_hit": {}`).
    """


class JsonType:
    """Metadata in `Annotated` that checks, encodes and describes a field's value.

    The annotation's own type is checked first; a JsonType adds what the type cannot say.
    Several stack and apply in order: `Annotated[float, MetersPerSecond(4), RangeMinMax]`
    converts the speed, then writes the pair as `range_min`/`range_max`.

    `encode` gets the Python value and returns its JSON form; parts and tuples in what it
    returns are written as usual. A JsonType that leaves `encode` alone lets the inner type
    write the value, metadata nested inside it included.
    """

    def validate(self, name: str, value: Any) -> None:
        """Checks beyond the type.

        Args:
            name (str): The field name, for the error message.
            value (Any): The value, already checked against the annotation's type.

        Raises:
            ValueError: The value breaks the rule.
        """

    def encode(self, value: Any) -> Any:
        """The JSON form of the value.

        Args:
            value (Any): The value, already validated.
        """
        return value

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        """The schema of the written value.

        Args:
            inner (dict[str, Any]): The schema of the annotation's type, or of the metadata
                before.
        """
        return inner

    def decode(self, data: Any) -> Any:
        """The value `encode` was given, from its parsed JSON form.

        Args:
            data (Any): The parsed JSON.

        Raises:
            TypeError: The metadata writes the value in another form and cannot read it back.
        """
        if type(self).encode is not JsonType.encode:
            raise TypeError(f"{type(self).__name__} cannot be read back from JSON.")
        return data


@dataclass(frozen=True, slots=True)
class Encoded(JsonType):
    """Writes the value through a function.

    Args:
        function (Callable[[Any], Any]): Turns the value into its JSON form.
        written (JsonSchema | Callable[[JsonSchema], JsonSchema], optional): The schema of
            what the function writes, or a function of the annotation type's schema. None
            keeps the annotation type's schema.
    """

    function: Callable[[Any], Any]
    written: dict[str, Any] | Callable[[dict[str, Any]], dict[str, Any]] | None = None

    def encode(self, value: Any) -> Any:
        return self.function(value)

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        if callable(self.written):
            return self.written(inner)
        return inner if self.written is None else self.written


@dataclass(frozen=True, slots=True)
class _Checked(JsonType):
    """Checks the value with `check`, then writes and reads it with `write`, so one ready-made
    marker does both."""

    check: JsonType
    write: JsonType

    def validate(self, name: str, value: Any) -> None:
        self.check.validate(name, value)
        self.write.validate(name, value)

    def encode(self, value: Any) -> Any:
        return self.write.encode(value)

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return self.write.schema(self.check.schema(inner))

    def decode(self, data: Any) -> Any:
        return self.write.decode(data)


# region Numbers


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


NonNegative = InRange(minimum=0)
Positive = InRange(minimum=0, min_exclusive=True)
AtLeastOne = InRange(minimum=1)
Chance = InRange(0, 1)
RedstoneSignal = InRange(0, 15)
LightLevel = InRange(0, 15)


@dataclass(frozen=True, slots=True)
class MetersPerSecond(JsonType):
    """A speed in blocks per second, or a `(min, max)` pair of them, as the game's speed value.

    Args:
        digits (int): The decimals kept.
    """

    digits: int

    def validate(self, name: str, value: Any) -> None:
        NonNegative.validate(name, value)

    def encode(self, value: Any) -> Any:
        if isinstance(value, (tuple, list)):
            return tuple(self.encode(speed) for speed in value)
        return round(0.152 * math.sqrt(value), self.digits)

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return NonNegative.schema(inner)


# endregion

# region Lists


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
        text = inner.get("type") == "string"
        limits = {
            "minLength" if text else "minItems": self.minimum,
            "maxLength" if text else "maxItems": self.maximum,
        }
        return inner | {
            key: limit for key, limit in limits.items() if limit is not None
        }


NonEmpty = Length(minimum=1)
ShortTag = Length(maximum=64)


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


# endregion

# region Ranges


@dataclass(frozen=True, slots=True)
class OrderedPair(JsonType):
    """A `(min, max)` pair with min not above max."""

    def validate(self, name: str, value: Any) -> None:
        if value[0] > value[1]:
            raise ValueError(f"'{name}' minimum must not be greater than its maximum.")


Ordered = OrderedPair()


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


MinMax = Bounds("min", "max")
ExactMinMax = Bounds("min", "max", exact=True)
"""A range as `min`/`max`, a single number as both ends."""
RangeMinMax = Bounds("range_min", "range_max")
ExactRangeMinMax = Bounds("range_min", "range_max", exact=True)
"""A range as `range_min`/`range_max`, a single number as both ends."""
XpRange = Bounds("minXP", "maxXP", exact=True)
DespawnDistance = Bounds("min_distance", "max_distance")


@dataclass(frozen=True, slots=True)
class NumeratorDenominator(JsonType):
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


Fraction = NumeratorDenominator()


# endregion

# region References


@cache
def _vanilla_ids(kind: str, experimental: bool) -> frozenset[str]:
    """The vanilla ids of a kind, with the experimental ones when `experimental`."""
    if kind == "item":
        from anvil.api.vanilla import vanilla_items_ids
        from anvil.beta.vanilla import beta_vanilla_items_ids as beta_items_ids

        return frozenset(
            [*vanilla_items_ids(), *(beta_items_ids() if experimental else ())]
        )
    if kind == "block":
        from anvil.api.vanilla import vanilla_block_ids
        from anvil.beta.vanilla import beta_vanilla_block_ids as beta_block_ids

        return frozenset(
            [*vanilla_block_ids(), *(beta_block_ids() if experimental else ())]
        )
    from anvil.api.vanilla import vanilla_entities_ids
    from anvil.beta.vanilla import beta_vanilla_entities_ids as beta_entities_ids

    return frozenset(
        [*vanilla_entities_ids(), *(beta_entities_ids() if experimental else ())]
    )


def check_vanilla_object(
    kind: Literal["item", "block", "entity"], identifier: Any, field: str = ""
) -> None:
    """Refuses a vanilla identifier that names no vanilla object of its kind, or one of
    Minecraft beta (preview) releases without `features.experimental`. Other identifiers pass.

    Args:
        kind (Literal["item", "block", "entity"]): What the identifier names.
        identifier (Identifier): The identifier checked.
        field (str, optional): The field it was given to, for the error message.

    Raises:
        BetaError: When the object is a beta one and `features.experimental` is off.
        ValueError: When it is not a vanilla object of that kind.
    """
    from anvil.lib.config import CONFIG, BetaError

    if not identifier.is_vanilla:
        return
    vanilla_id = f"{identifier.namespace}:{identifier.name}"
    if vanilla_id in _vanilla_ids(kind, CONFIG._EXPERIMENTAL):
        return
    label = kind.capitalize()
    where = f" Field [{field}]" if field else ""
    if vanilla_id in _vanilla_ids(kind, True):
        raise BetaError(
            f"Vanilla {kind} '{identifier}' is experimental: turn on "
            f"features.experimental in anvilconfig.json. {label} [{identifier}]{where}"
        )
    types = "MinecraftEntityTypes" if kind == "entity" else f"Minecraft{label}Types"
    raise ValueError(
        f"Invalid vanilla {kind} '{identifier}'. Please use a valid vanilla "
        f"{kind} from {types}. {label} [{identifier}]{where}"
    )


@dataclass(frozen=True, slots=True)
class VanillaId(JsonType):
    """A reference to an item, block or entity. A vanilla `Identifier`, such as one from
    `MinecraftItemTypes`, must name a vanilla object of that kind, and so must the name of a
    `BlockDescriptor`. An `Item`, `Block` or `Entity` checked itself when it was created, and
    a plain string is written as given.

    Args:
        kind (Literal["item", "block", "entity"]): What the reference names.
    """

    kind: Literal["item", "block", "entity"]

    def validate(self, name: str, value: Any) -> None:
        from anvil.api.blocks.descriptor import BlockDescriptor

        from .identifier import Identifier

        if isinstance(value, BlockDescriptor):
            value = value.name
        if isinstance(value, Identifier):
            check_vanilla_object(self.kind, value, name)


ItemId = VanillaId("item")
BlockId = VanillaId("block")
EntityId = VanillaId("entity")


AsIdentifier = Encoded(lambda value: getattr(value, "identifier", value), STRING)
"""Anything with an `identifier`, such as a `JsonFile`, an `Entity` or an `Item`, as that
identifier; any other value, such as a plain string, as given."""


def _block_name(value: Any) -> Any:
    from anvil.api.blocks.descriptor import BlockDescriptor

    if isinstance(value, BlockDescriptor):
        return value.name
    return getattr(value, "identifier", value)


def _block_states(value: Any) -> dict[str, Any] | None:
    """`{"name": ..., "states": ...}` for a `BlockDescriptor` with states, else None."""
    from anvil.api.blocks.descriptor import BlockDescriptor

    if isinstance(value, BlockDescriptor) and value.states:
        return {"name": value.name, "states": dict(value.states)}
    return None


_BLOCK_OBJECT = _object_schema(
    {"name": STRING, "states": {"type": "object"}}, optional=("states",)
)

BlockObject = _Checked(
    BlockId,
    Encoded(
        lambda value: _block_states(value) or {"name": _block_name(value)},
        _BLOCK_OBJECT,
    ),
)
"""A block as `{"name": ..., "states": ...}`, `states` only when it has any. A vanilla block
is checked as `BlockId` checks it."""

BlockSpecifier = _Checked(
    BlockId,
    Encoded(
        lambda value: _block_states(value) or _block_name(value),
        {"anyOf": [STRING, _BLOCK_OBJECT]},
    ),
)
"""A block as its identifier, or as `{"name": ..., "states": ...}` when it has states. A
vanilla block is checked as `BlockId` checks it."""


def _faces(value: Any) -> list[str]:
    from anvil.lib.jsonmodel.enums import expand_block_face_sides

    return [str(face) for face in expand_block_face_sides(list(value))]


ExpandFaces = Encoded(_faces)
"""Block faces with `side` and `all` written as the faces they stand for."""


# endregion

# region Objects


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


ItemObject = _Checked(ItemId, Wrapped("item"))
"""An item as `{"item": ...}`. A vanilla item is checked as `ItemId` checks it."""
IdentifierObject = Wrapped("identifier")
ColorMap = Wrapped("color_map")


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


Merged = _Merged()


Payload = Encoded(lambda group: group.__payload__(), {"type": "object"})
"""A `ComponentGroup` as the object of its components."""


def _pairs(pairs: Any) -> dict[str, Any]:
    return {
        str(getattr(key, "identifier", key)): getattr(item, "identifier", item)
        for key, item in pairs
    }


def _pairs_schema(inner: dict[str, Any]) -> dict[str, Any]:
    pair = inner.get("items", {}).get("prefixItems", [{}, {}])
    return {"type": "object", "additionalProperties": pair[1]}


Pairs = Encoded(_pairs, _pairs_schema)
"""`(key, value)` pairs as one object. A key or value with an `identifier`, such as an
`Entity`, is written as that identifier; a key as text, a value as it is."""


# endregion

# region Switches


def _kept(value: Any) -> Any:
    if isinstance(value, bool):
        return KeptObject() if value else None
    return KeptObject(value.__json__())


def _kept_schema(inner: dict[str, Any]) -> dict[str, Any]:
    if inner.get("type") == "boolean":
        return {"type": "object", "additionalProperties": False}
    return inner


Kept = Encoded(_kept, _kept_schema)
"""Written even when empty: a part with no options as `{}`, a switch as `{}` when True and
left out when False."""


FitToFrame = Encoded(
    lambda value: KeptObject() if value else False,
    {"anyOf": [{"type": "object", "additionalProperties": False}, {"const": False}]},
)
"""True as `{}`, the way Blockbench writes it; False as `false`."""


YesNo = Encoded(lambda value: "yes" if value else "no", {"enum": ["yes", "no"]})
"""True as `"yes"`, False as `"no"`."""


# endregion

# region Events


def _trigger(value: Any) -> Any:
    from anvil.api.core.components import EventTrigger
    from anvil.lib.jsonmodel.enums import FilterSubject

    if isinstance(value, str):
        return EventTrigger(event=value, target=FilterSubject.Self)
    return value


def _trigger_schema(inner: dict[str, Any]) -> dict[str, Any]:
    arms = inner.get("anyOf", [inner])
    return next((arm for arm in arms if "$ref" in arm), inner)


Trigger = Encoded(_trigger, _trigger_schema)
"""An event name as `{"event": name, "target": "self"}`; an `EventTrigger` as it is. The game
reads a bare event name only on some keys, so a name is always written in full."""


def _event_name(value: str) -> str:
    """Parses an event name as `name` or `namespace:name`. Currently applies no rules."""
    from .identifier import VANILLA_NAMESPACE, Identifier

    return value
    if value.startswith(f"{VANILLA_NAMESPACE}:"):
        return value
    return Identifier.parse(value, object_type="Event")


EventName = Encoded(_event_name, STRING)
"""An event name, parsed as a project identifier: `"size"` is `"<namespace>:size"`.
A `minecraft:` event is left as is; a name in any other namespace, or one that is not
a valid identifier, is refused."""


# endregion

# region Names


EffectName = Encoded(lambda value: str(value).removeprefix("minecraft:"), STRING)
"""A name without its `minecraft:` namespace."""


def _in_project(value: str) -> str:
    from anvil.lib.config import CONFIG

    return value if ":" in value else f"{CONFIG.NAMESPACE}:{value}"


PropertyName = Encoded(_in_project)
"""A name in the project namespace when it has none: `"size"` is `"<namespace>:size"`."""


@dataclass(frozen=True, slots=True)
class IndexInto(JsonType):
    """A position in `names` as the name at that position.

    Args:
        names (tuple[str, ...]): The names, in order.
    """

    names: tuple[str, ...]

    def encode(self, value: Any) -> Any:
        return self.names[value]

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return {"enum": list(self.names)}


def _icon_texture(value: Any) -> dict[str, str]:
    from anvil.lib.config import CONFIG

    if isinstance(value, Enum):
        return {"default": value.value}
    return {"default": f"{CONFIG.NAMESPACE}:{value}"}


IconTexture = Encoded(_icon_texture, _object_schema({"default": STRING}))
"""An item's textures as `{"default": "<namespace>:<color texture>"}`, or a vanilla short
name as `{"default": "<short name>"}`."""


# endregion

# region Colors


_COLOR_SCHEMA: dict[str, Any] = {
    "anyOf": [
        {"type": "string", "pattern": "^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$"},
        {
            "type": "array",
            "items": {"type": "number", "minimum": 0},
            "minItems": 3,
            "maxItems": 4,
        },
    ]
}
"""A color as the game reads it: a `#rrggbb(aa)` string, or three or four numbers."""


def _convert_color(target: Any = None) -> Callable[[Any], Any]:
    """A function writing a color in any format as `target`, or in its own format."""

    def convert(value: Any) -> Any:
        from anvil.lib.lib import AnvilFormatter

        if target is None:
            return AnvilFormatter.convert_color(value)
        return AnvilFormatter.convert_color(value, target)

    return convert


def _channels(count: int, item: dict[str, Any]) -> dict[str, Any]:
    """An array of `count` color channels."""
    return {"type": "array", "items": item, "minItems": count, "maxItems": count}


_UNIT = {"type": "number", "minimum": 0, "maximum": 1}
_BYTE = {"type": "integer", "minimum": 0, "maximum": 255}

Hex = Encoded(
    _convert_color(HexRGB), {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"}
)
"""A color in any format as a `#rrggbb` string."""

AnyColor = Encoded(_convert_color(), _COLOR_SCHEMA)
"""A color in any format, written in that format. A hex string is written in full, in
lower case."""

RGBColor = Encoded(_convert_color(RGB), _channels(3, _UNIT))
"""A color in any format as three numbers from 0 to 1."""

RGBAColor = Encoded(_convert_color(RGBA), _channels(4, _UNIT))
"""A color in any format as four numbers from 0 to 1."""


def _rgb255(value: Any) -> Any:
    if isinstance(value, str) and len(value.removeprefix("#")) in (4, 8):
        raise ValueError(
            f"The color {value} has an alpha channel; give only the color channels."
        )
    return _convert_color(RGB255)(value)


RGB255Color = Encoded(_rgb255, _channels(3, _BYTE))
"""A color without alpha, in any format, as three whole numbers from 0 to 255. A hex color
with an alpha channel is refused."""

RGBA255Color = Encoded(_convert_color(RGBA255), _channels(4, _BYTE))
"""A color in any format as four whole numbers from 0 to 255."""


# endregion

# region Keyframes


_TIME = InRange(0.0, 1.0)


def _frames(
    value: Any,
) -> list[tuple[float, Any]] | tuple[tuple[float, Any], ...] | None:
    """The `(time, value)` keyframes, or None when the value is a single one."""
    if isinstance(value, (list, tuple)) and (
        not value
        or all(isinstance(frame, (tuple, list)) and len(frame) == 2 for frame in value)
    ):
        return value
    return None


def _over_the_day(value: dict[str, Any]) -> dict[str, Any]:
    """The schema of a single value, or of keyframes of it keyed by time of day."""
    return {
        "anyOf": [
            value,
            {
                "type": "object",
                "propertyNames": {"pattern": "^(0(\\.[0-9]+)?|1(\\.0+)?)$"},
                "additionalProperties": value,
            },
        ]
    }


@dataclass(frozen=True, slots=True)
class KeyFramed(JsonType):
    """A number, or `(time, number)` keyframes written as `{"<time>": number}` over the day.
    Each time must be from 0.0 to 1.0.

    Args:
        minimum (float, optional): The lowest value, of the number or of every keyframe.
        maximum (float, optional): The highest value, of the number or of every keyframe.
    """

    minimum: float | None = None
    maximum: float | None = None

    def validate(self, name: str, value: Any) -> None:
        frames = _frames(value)
        values = InRange(self.minimum, self.maximum)
        if frames is None:
            values.validate(name, value)
            return
        if not frames:
            raise ValueError(f"'{name}' must have at least 1 keyframe, got 0.")
        for index, (time, frame_value) in enumerate(frames):
            _TIME.validate(f"{name}[{index}] time", time)
            values.validate(f"{name}[{index}] value", frame_value)

    def encode(self, value: Any) -> Any:
        frames = _frames(value)
        if frames is None:
            return value
        return {str(time): frame_value for time, frame_value in frames}

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return _over_the_day(InRange(self.minimum, self.maximum).schema(NUMBER))


class _KeyFramedColor(JsonType):
    """A color in any format, or `(time, color)` keyframes written as `{"<time>": color}` over
    the day. Each time must be from 0.0 to 1.0. A hex color is written in full, in lower
    case."""

    def validate(self, name: str, value: Any) -> None:
        frames = _frames(value)
        if frames is None:
            return
        if not frames:
            raise ValueError(f"'{name}' must have at least 1 keyframe, got 0.")
        for index, (time, _) in enumerate(frames):
            _TIME.validate(f"{name}[{index}] time", time)

    def encode(self, value: Any) -> Any:
        from anvil.lib.lib import AnvilFormatter

        frames = _frames(value)
        if frames is None:
            return AnvilFormatter.convert_color(value)
        return {
            str(time): AnvilFormatter.convert_color(color) for time, color in frames
        }

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return _over_the_day(_COLOR_SCHEMA)


KeyFramedColor = _KeyFramedColor()
"""A color in any format, or `(time, color)` keyframes written as `{"<time>": color}` over
the day. Each time must be from 0.0 to 1.0. A hex color is written in full, in lower case."""


# endregion
