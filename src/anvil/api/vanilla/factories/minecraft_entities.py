import re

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


def _make_factory(name: str):
    identifier = _NAMES.get(name, f"minecraft:{_to_snake(name)}")

    def factory() -> Identifier:
        return Identifier.parse(identifier, vanilla=True)

    factory.__name__ = name
    factory.__qualname__ = name
    factory.__doc__ = f"Factory for {identifier}"
    return factory


_ENTITY_IDS: frozenset[str] | None = None


def __getattr__(name: str):
    global _ENTITY_IDS
    if not name or name.startswith("_") or not name[0].isupper():
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if _ENTITY_IDS is None:
        from anvil.api.vanilla.entities import vanilla_entities_ids

        _ENTITY_IDS = frozenset(vanilla_entities_ids())
    identifier = _NAMES.get(name, f"minecraft:{_to_snake(name)}")
    if identifier not in _ENTITY_IDS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    func = _make_factory(name)
    globals()[name] = func
    return func
