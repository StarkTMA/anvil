import re
from typing import Any

from anvil.api.blocks.descriptor import BlockDescriptor
from anvil.lib.config import require_preview
from anvil.lib.jsonmodel import Identifier

_PREVIEW_STATES: dict[str, frozenset[str]] = {
    "minecraft:powered_repeater": frozenset({"locked"}),
    "minecraft:scaffolding": frozenset({"bottom"}),
    "minecraft:unpowered_repeater": frozenset({"locked"}),
}

_STATE_KEYS: dict[str, str] = {
    "minecraft_block_face": "minecraft:block_face",
    "minecraft_cardinal_direction": "minecraft:cardinal_direction",
    "minecraft_connection_down": "minecraft:connection_down",
    "minecraft_connection_east": "minecraft:connection_east",
    "minecraft_connection_north": "minecraft:connection_north",
    "minecraft_connection_south": "minecraft:connection_south",
    "minecraft_connection_up": "minecraft:connection_up",
    "minecraft_connection_west": "minecraft:connection_west",
    "minecraft_corner": "minecraft:corner",
    "minecraft_facing_direction": "minecraft:facing_direction",
    "minecraft_multi_block_part": "minecraft:multi_block_part",
    "minecraft_sixteen_way_rotation": "minecraft:sixteen_way_rotation",
    "minecraft_vertical_half": "minecraft:vertical_half",
}


def _to_snake(s: str) -> str:
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s)
    s = re.sub(r"([a-z\d])([A-Z])", r"\1_\2", s)
    s = re.sub(r"([a-zA-Z])(\d+)", r"\1_\2", s)
    return s.lower()


def _make_factory(name: str, *, preview_only: bool = False):
    identifier = f"minecraft:{_to_snake(name)}"
    preview_states = _PREVIEW_STATES.get(identifier, frozenset())

    def factory(**states: Any) -> Identifier | BlockDescriptor:
        if preview_only:
            require_preview(f"MinecraftBlockTypes.{name}")
        states = {_STATE_KEYS.get(k, k): v for k, v in states.items() if v is not None}
        if preview_states:
            for key in states:
                if key in preview_states:
                    require_preview(f"MinecraftBlockTypes.{name}({key})")
        block_id = Identifier.parse(identifier, vanilla=True)
        if states:
            return BlockDescriptor(name=block_id, states=states)
        return block_id

    factory.__name__ = name
    factory.__qualname__ = name
    factory.__doc__ = (
        f"[PREVIEW] Factory for {identifier}"
        if preview_only
        else f"Factory for {identifier}"
    )
    return factory


def __getattr__(name: str):
    from anvil.api.vanilla.blocks import preview_vanilla_block_ids, vanilla_block_ids

    if name.startswith("_"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    identifier = f"minecraft:{_to_snake(name)}"
    if identifier in vanilla_block_ids():
        preview_only = False
    elif identifier in preview_vanilla_block_ids():
        preview_only = True
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    func = _make_factory(name, preview_only=preview_only)
    globals()[name] = func
    return func
