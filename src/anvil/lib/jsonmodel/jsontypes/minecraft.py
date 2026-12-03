"""Minecraft domain field metadata markers: blocks, items, and actors."""

import math
from dataclasses import dataclass
from enum import Enum
from typing import Any

from .base import STRING, Encoded, JsonType, VanillaId, _Checked, _object_schema
from .constraints import Bounds, InRange, NonNegative
from .objects import Wrapped

# region Blocks

BlockId = VanillaId("block")
RedstoneSignal = InRange(0, 15)
LightLevel = InRange(0, 15)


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

# region Items

ItemId = VanillaId("item")

ItemObject = _Checked(ItemId, Wrapped("item"))
"""An item as `{"item": ...}`. A vanilla item is checked as `ItemId` checks it."""


def _icon_texture(value: Any) -> dict[str, str]:
    from anvil.lib.config import CONFIG

    if isinstance(value, Enum):
        return {"default": value.value}
    return {"default": f"{CONFIG.NAMESPACE}:{value}"}


IconTexture = Encoded(_icon_texture, _object_schema({"default": STRING}))
"""An item's textures as `{"default": "<namespace>:<color texture>"}`, or a vanilla short
name as `{"default": "<short name>"}`."""

# endregion

# region Actors

EntityId = VanillaId("entity")

XpRange = Bounds("minXP", "maxXP", exact=True)
DespawnDistance = Bounds("min_distance", "max_distance")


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
    from ..identifier import VANILLA_NAMESPACE, Identifier

    return value
    if value.startswith(f"{VANILLA_NAMESPACE}:"):
        return value
    return Identifier.parse(value, object_type="Event")


EventName = Encoded(_event_name, STRING)
"""An event name, parsed as a project identifier: `"size"` is `"<namespace>:size"`.
A `minecraft:` event is left as is; a name in any other namespace, or one that is not
a valid identifier, is refused."""


EffectName = Encoded(lambda value: str(value).removeprefix("minecraft:"), STRING)
"""A name without its `minecraft:` namespace."""

# endregion
