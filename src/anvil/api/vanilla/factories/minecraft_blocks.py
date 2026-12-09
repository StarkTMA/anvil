import re
from typing import Any

from anvil.api.blocks.descriptor import BlockDescriptor
from anvil.api.vanilla.blocks import BlockStateKeys as BlockStateKeys
from anvil.lib.jsonmodel import Identifier

_STATE_KEYS: dict[str, str] = {
    key.value.replace(":", "_"): key.value for key in BlockStateKeys if ":" in key.value
}
_VALID_STATE_KEYS: frozenset[str] = frozenset(key.value for key in BlockStateKeys)
_BLOCK_IDS: frozenset[str] | None = None


def _to_snake(s: str) -> str:
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s)
    s = re.sub(r"([a-z\d])([A-Z])", r"\1_\2", s)
    s = re.sub(r"([a-zA-Z])(\d+)", r"\1_\2", s)
    return s.lower()


def _make_factory(name: str):
    identifier = f"minecraft:{_to_snake(name)}"

    def factory(**states: Any) -> Identifier | BlockDescriptor:
        resolved = {}
        for k, v in states.items():
            if v is None:
                continue
            mapped = _STATE_KEYS.get(k, k)
            if mapped not in _VALID_STATE_KEYS:
                raise ValueError(
                    f"Unknown vanilla block state '{k}' for '{identifier}'."
                )
            resolved[mapped] = v
        block_id = Identifier.parse(identifier, vanilla=True)
        if resolved:
            return BlockDescriptor(name=block_id, states=resolved)
        return block_id

    factory.__name__ = name
    factory.__qualname__ = name
    factory.__doc__ = f"Factory for {identifier}"
    return factory


def __getattr__(name: str):
    global _BLOCK_IDS
    if not name or name.startswith("_") or not name[0].isupper():
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if _BLOCK_IDS is None:
        from anvil.api.vanilla.blocks import vanilla_block_ids

        _BLOCK_IDS = frozenset(vanilla_block_ids())
    identifier = f"minecraft:{_to_snake(name)}"
    if identifier not in _BLOCK_IDS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    func = _make_factory(name)
    globals()[name] = func
    return func
