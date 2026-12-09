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


_STR_METHODS = frozenset(name for name in dir(str) if not name.startswith("_"))


def _check_variable_name(cls: type, name: str) -> None:
    """Refuses a variable name that would replace something the class defines, such as
    `handle` or a helper. Names of `str` methods, like `count`, are free to use."""
    from anvil.api.logic.molang.core import Molang

    if (
        not isinstance(name, str)
        or not name
        or not name.replace(".", "_").isidentifier()
    ):
        raise ValueError(f"'{name}' is not a valid Molang variable name.")
    for klass in cls.__mro__:
        if klass in (str, object):
            continue
        if name in vars(klass) and not (
            klass is cls and isinstance(vars(klass)[name], Molang)
        ):
            raise ValueError(
                f"'{name}' is already defined by {klass.__name__} and cannot be used "
                f"as a {cls.__name__} variable name."
            )


class _VarMeta(type):
    def __getattribute__(cls, name):
        if name in _STR_METHODS:
            return cls.__query__(cls, type.__getattribute__(cls, "handle"), name)
        return super().__getattribute__(name)

    def __getattr__(cls, name):
        if name.startswith("_"):
            raise AttributeError(name)
        val = cls.__query__(cls, cls.handle, name)
        setattr(cls, name, val)
        return val


_HAND_SLOT_NAMES = ("slot.weapon.mainhand", "slot.weapon.offhand")
_HAND_NAMES = ("main_hand", "off_hand")


def _hand(query: str, value):
    """A hand slot: 0 or 1, 'main_hand' or 'off_hand', or, in Minecraft Preview releases,
    `Slots.Mainhand` or `Slots.Offhand`, refused without `features.preview`.
    Molang passes as is."""
    from anvil.api.logic.molang.core import Molang
    from anvil.lib.config import require_preview

    if isinstance(value, str) and not isinstance(value, Molang):
        if value in _HAND_NAMES:
            return value
        if value not in _HAND_SLOT_NAMES:
            raise ValueError(
                f"{query} takes a hand: 0, 1, 'main_hand', 'off_hand', Slots.Mainhand or Slots.Offhand, got {value!r}."
            )
        require_preview(f"{query} {value}")
        return value
    return _in_range("hand", value, 0, 1)
