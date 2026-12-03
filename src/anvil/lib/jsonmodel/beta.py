"""`@beta`, which marks what belongs to Minecraft beta (preview) releases."""

import functools
from collections.abc import Callable
from typing import Any, overload


@overload
def beta[T](declaration: T, /) -> T: ...
@overload
def beta[T](*, name: str) -> Callable[[T], T]: ...
def beta(declaration: Any = None, /, *, name: str | None = None) -> Any:
    """Marks a class or method of Minecraft beta (preview) releases. An instance of a class
    is refused on export, a method on call, unless `features.experimental` is on in
    anvilconfig.json. Start its docstring with `[BETA]`, which is what autocomplete shows:

        @beta
        class EntityReflectProjectiles(JsonComponent):
            '''[BETA] Allows an entity to reflect projectiles.'''

    The error names the class or `Class.method`; pass `name` to name it otherwise:
    `@beta(name="Filter.speed")`. Put `@classmethod` or `@staticmethod` above `@beta`.
    """
    if declaration is None:
        return lambda target: _mark_beta(target, name)
    return _mark_beta(declaration, name)


def _mark_beta(declaration: Any, name: str | None) -> Any:
    if isinstance(declaration, type):
        setattr(declaration, "__anvil_beta__", name or declaration.__name__)
        return declaration
    if not callable(declaration):
        raise TypeError(f"@beta takes a class or a function, got {declaration!r}.")
    function = declaration
    label = name or function.__qualname__

    @functools.wraps(function)
    def gated(*args: Any, **kwargs: Any) -> Any:
        from anvil.lib.config import require_experimental

        require_experimental(label)
        return function(*args, **kwargs)

    setattr(gated, "__anvil_beta__", label)
    return gated


def is_beta(declaration: Any) -> bool:
    """Whether a class or function is marked with `@beta`."""
    return bool(getattr(declaration, "__anvil_beta__", False))
