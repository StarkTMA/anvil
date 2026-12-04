import re

from anvil.lib.config import require_preview
from anvil.lib.jsonmodel import Identifier

_NAMES: dict[str, str] = {
    "VillagerV2": "minecraft:villager_v2",
    "ZombieVillagerV2": "minecraft:zombie_villager_v2",
}


def _to_snake(s: str) -> str:
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s)
    s = re.sub(r"([a-z\d])([A-Z])", r"\1_\2", s)
    s = re.sub(r"([a-zA-Z])(\d+)", r"\1_\2", s)
    return s.lower()


def _make_factory(name: str, *, preview_only: bool = False):
    identifier = _NAMES.get(name, f"minecraft:{_to_snake(name)}")

    def factory() -> Identifier:
        if preview_only:
            require_preview(f"MinecraftEntityTypes.{name}")
        return Identifier.parse(identifier, vanilla=True)

    factory.__name__ = name
    factory.__qualname__ = name
    factory.__doc__ = (
        f"[PREVIEW] Factory for {identifier}"
        if preview_only
        else f"Factory for {identifier}"
    )
    return factory


def __getattr__(name: str):
    from anvil.api.vanilla.entities import (
        preview_vanilla_entities_ids,
        vanilla_entities_ids,
    )

    if name.startswith("_"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    identifier = _NAMES.get(name, f"minecraft:{_to_snake(name)}")
    if identifier in vanilla_entities_ids():
        preview_only = False
    elif identifier in preview_vanilla_entities_ids():
        preview_only = True
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    func = _make_factory(name, preview_only=preview_only)
    globals()[name] = func
    return func
