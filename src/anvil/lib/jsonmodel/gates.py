"""`@preview` and `@experimental` decorators for gating Minecraft Preview and experimental features."""

import functools
from collections.abc import Callable
from typing import Any, overload


def _mark_gate(
    declaration: Any,
    name: str | None,
    attr: str,
    require: Callable[[str], None],
) -> Any:
    if isinstance(declaration, type):
        setattr(declaration, attr, name or declaration.__name__)
        return declaration
    if not callable(declaration):
        raise TypeError(
            f"Gate decorator takes a class or a function, got {declaration!r}."
        )
    function = declaration
    label = name or function.__qualname__

    @functools.wraps(function)
    def gated(*args: Any, **kwargs: Any) -> Any:
        require(label)
        return function(*args, **kwargs)

    setattr(gated, attr, label)
    return gated


@overload
def preview[T](declaration: T, /) -> T: ...
@overload
def preview[T](*, name: str) -> Callable[[T], T]: ...
def preview(declaration: Any = None, /, *, name: str | None = None) -> Any:
    """Marks a class or method of Minecraft Preview releases. An instance of a class
    is refused on export, a method on call, unless `features.preview` is on in
    anvilconfig.json. Start its docstring with `[PREVIEW]`, which is what autocomplete shows:

        @preview
        class EntityReflectProjectiles(JsonComponent):
            '''[PREVIEW] Allows an entity to reflect projectiles.'''

    The error names the class or `Class.method`; pass `name` to name it otherwise:
    `@preview(name="Filter.speed")`. Put `@classmethod` or `@staticmethod` above `@preview`.
    """
    from anvil.lib.config import require_preview

    if declaration is None:
        return lambda target: _mark_gate(
            target, name, "__anvil_preview__", require_preview
        )
    return _mark_gate(declaration, name, "__anvil_preview__", require_preview)


@overload
def experimental[T](declaration: T, /) -> T: ...
@overload
def experimental[T](*, name: str) -> Callable[[T], T]: ...
def experimental(declaration: Any = None, /, *, name: str | None = None) -> Any:
    """Marks a class or method that requires Minecraft experimental toggles. An instance of
    a class is refused on export, a method on call, unless `features.experimental` is on in
    anvilconfig.json. Start its docstring with `[EXPERIMENTAL]`.

    The error names the class or `Class.method`; pass `name` to name it otherwise.
    Put `@classmethod` or `@staticmethod` above `@experimental`.
    """
    from anvil.lib.config import require_experimental

    if declaration is None:
        return lambda target: _mark_gate(
            target, name, "__anvil_experimental__", require_experimental
        )
    return _mark_gate(declaration, name, "__anvil_experimental__", require_experimental)


def is_preview(declaration: Any) -> bool:
    """Whether a class or function is marked with `@preview`."""
    return bool(getattr(declaration, "__anvil_preview__", False))


def is_experimental(declaration: Any) -> bool:
    """Whether a class or function is marked with `@experimental`."""
    return bool(getattr(declaration, "__anvil_experimental__", False))
