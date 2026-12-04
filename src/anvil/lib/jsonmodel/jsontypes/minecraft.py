"""Minecraft domain field metadata markers: vanilla checks, blocks, items, and actors."""

import math
from dataclasses import dataclass
from enum import Enum, StrEnum
from functools import cache
from typing import Any, Literal

from ..identifier import Identifier
from .base import STRING, Encoded, JsonType, _Checked, _object_schema
from .constraints import Bounds, InRange, NonNegative
from .objects import Wrapped

__all__ = [
    "BlockId",
    "BlockObject",
    "BlockSpecifier",
    "BlockStateName",
    "ComponentGroupName",
    "DespawnDistance",
    "EffectName",
    "EntityId",
    "EventName",
    "ExpandFaces",
    "IconTexture",
    "ItemId",
    "ItemObject",
    "LightLevel",
    "MetersPerSecond",
    "Namespaced",
    "PropertyName",
    "RedstoneSignal",
    "Trigger",
    "VanillaId",
    "XpRange",
    "check_vanilla_object",
]

# region Constants

_BLOCK_OBJECT = _object_schema(
    {"name": STRING, "states": {"type": "object"}}, optional=("states",)
)

# endregion

# region Functions


def _block_name(value: Any) -> Any:
    from anvil.api.blocks.descriptor import BlockDescriptor

    if isinstance(value, BlockDescriptor):
        return value.name
    return getattr(value, "identifier", value)


def _block_state_name(value: Any) -> str:
    if isinstance(value, StrEnum):
        return str(value)
    return Identifier.resolve(value, object_type="Block State")


def _block_states(value: Any) -> dict[str, Any] | None:
    """`{"name": ..., "states": ...}` for a `BlockDescriptor` with states, else None."""
    from anvil.api.blocks.descriptor import BlockDescriptor

    if isinstance(value, BlockDescriptor) and value.states:
        return {"name": value.name, "states": dict(value.states)}
    return None


def _faces(value: Any) -> list[str]:
    from anvil.lib.jsonmodel.enums import expand_block_face_sides

    return [str(face) for face in expand_block_face_sides(list(value))]


def _icon_texture(value: Any) -> dict[str, str]:
    from anvil.lib.config import CONFIG

    if isinstance(value, Enum):
        return {"default": value.value}
    return {"default": f"{CONFIG.NAMESPACE}:{value}"}


def _trigger(value: Any) -> Any:
    from anvil.api.core.components import EventTrigger
    from anvil.lib.jsonmodel.enums import FilterSubject

    if isinstance(value, str):
        return EventTrigger(event=value, target=FilterSubject.Self)
    return value


def _trigger_schema(inner: dict[str, Any]) -> dict[str, Any]:
    arms = inner.get("anyOf", [inner])
    return next((arm for arm in arms if "$ref" in arm), inner)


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


# endregion

# region Classes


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


@dataclass(frozen=True, slots=True)
class Namespaced(JsonType):
    """A name, or a list of names, resolved into `<namespace>:<name>`. A `minecraft:` name is
    left as is; a foreign namespace or invalid identifier is refused.

    Args:
        object_type (str): What the name is for, used in error messages.
    """

    object_type: str = "Name"

    def encode(self, value: Any) -> Any:
        if isinstance(value, (list, tuple)):
            return [
                Identifier.resolve(item, object_type=self.object_type) for item in value
            ]
        return Identifier.resolve(value, object_type=self.object_type)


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

        if isinstance(value, BlockDescriptor):
            value = value.name
        if isinstance(value, Identifier):
            check_vanilla_object(self.kind, value, name)


# endregion

# region Block Markers

BlockId = VanillaId("block")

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

BlockStateName = Encoded(_block_state_name, STRING)
"""A block state name in the project namespace when it has none: `"lit"` is `"<namespace>:lit"`.
A `minecraft:` state or `StrEnum` vanilla state is left as is."""

ExpandFaces = Encoded(_faces)
"""Block faces with `side` and `all` written as the faces they stand for."""

LightLevel = InRange(0, 15)
RedstoneSignal = InRange(0, 15)

# endregion

# region Item Markers

IconTexture = Encoded(_icon_texture, _object_schema({"default": STRING}))
"""An item's textures as `{"default": "<namespace>:<color texture>"}`, or a vanilla short
name as `{"default": "<short name>"}`."""

ItemId = VanillaId("item")

ItemObject = _Checked(ItemId, Wrapped("item"))
"""An item as `{"item": ...}`. A vanilla item is checked as `ItemId` checks it."""

# endregion

# region Actor Markers

ComponentGroupName = Namespaced("Component Group")
"""A component group name, or a list of them, parsed as project identifiers: `"adult"` is
`"<namespace>:adult"`. A `minecraft:` group is left as is; a name in any other namespace, or
one that is not a valid identifier, is refused."""

DespawnDistance = Bounds("min_distance", "max_distance")

EffectName = Encoded(lambda value: str(value).removeprefix("minecraft:"), STRING)
"""A name without its `minecraft:` namespace."""

EntityId = VanillaId("entity")

EventName = Namespaced("Event")
"""An event name, parsed as a project identifier: `"size"` is `"<namespace>:size"`.
A `minecraft:` event is left as is; a name in any other namespace, or one that is not
a valid identifier, is refused."""

PropertyName = Namespaced("Entity Property")
"""An entity property name in the project namespace when it has none: `"size"` is
`"<namespace>:size"`. A `minecraft:` property is left as is."""

Trigger = Encoded(_trigger, _trigger_schema)
"""An event name as `{"event": name, "target": "self"}`; an `EventTrigger` as it is. The game
reads a bare event name only on some keys, so a name is always written in full."""

XpRange = Bounds("minXP", "maxXP", exact=True)

# endregion
