def _in_range(name: str, value, low: int, high: int):
    """`value`, after checking that a number is from `low` to `high`. Molang passes as is."""
    if (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and not low <= value <= high
    ):
        raise ValueError(f"'{name}' must be from {low} to {high}, got {value}.")
    return value


def _list_of(query: str, what: str, values: list[str]) -> list[str]:
    """`values`, after checking it is a list rather than a single string."""
    if isinstance(values, str):
        raise TypeError(
            f"{query} takes a list of {what}, got the string {str(values)!r}. "
            f"Use {query}([{str(values)!r}])."
        )
    return list(values)


class _VarMeta(type):
    def __getattr__(cls, name):
        if name.startswith("_"):
            raise AttributeError(name)
        val = cls.__query__(cls, cls.handle, name)
        setattr(cls, name, val)
        return val


_HAND_SLOT_NAMES = ("slot.weapon.mainhand", "slot.weapon.offhand")
_HAND_NAMES = ("main_hand", "off_hand")


def _hand(query: str, value):
    """A hand slot: 0 or 1, 'main_hand' or 'off_hand', or, in Minecraft beta (preview)
    releases, `Slots.Mainhand` or `Slots.Offhand`, refused without `features.experimental`.
    Molang passes as is."""
    from anvil.api.logic.molang.core import Molang
    from anvil.lib.config import require_experimental

    if isinstance(value, str) and not isinstance(value, Molang):
        if value in _HAND_NAMES:
            return value
        if value not in _HAND_SLOT_NAMES:
            raise ValueError(
                f"{query} takes a hand: 0, 1, 'main_hand', 'off_hand', Slots.Mainhand or Slots.Offhand, got {value!r}."
            )
        require_experimental(f"{query} {value}")
        return value
    return _in_range("hand", value, 0, 1)
