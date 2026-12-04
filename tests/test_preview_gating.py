"""Preview and experimental gating tests: every standalone preview class in `**/preview.py`
is decorated with `@preview` and tagged `[PREVIEW]`, and `json_field(..., preview=True,
experimental=True)` + `@preview` + `@experimental` enforce their flags cleanly.
"""

import ast
import inspect
from pathlib import Path

import pytest

from anvil.lib import config
from anvil.lib.config import ExperimentalError, PreviewError
from anvil.lib.jsonmodel import (
    JsonObject,
    experimental,
    is_experimental,
    is_preview,
    json_field,
    preview,
)

SRC = Path(__file__).parent.parent / "src" / "anvil"


def _has_decorator(node: ast.ClassDef | ast.FunctionDef, name: str) -> bool:
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if isinstance(target, ast.Name) and target.id == name:
            return True
    return False


def _tagged(node: ast.ClassDef | ast.FunctionDef, tag: str) -> bool:
    return (ast.get_docstring(node) or "").startswith(tag)


def _preview_module_classes():
    for path in sorted((SRC / "api").rglob("preview.py")):
        if "vanilla" in path.parts:
            continue
        tree = ast.parse(path.read_text("utf-8"))
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                yield f"{path.relative_to(SRC)}:{node.lineno} {node.name}", node


PREVIEW_CLASSES = list(_preview_module_classes())


def test_every_preview_module_class_is_gated_and_tagged():
    """Every public class in `anvil/api/**/preview.py` has `@preview` and starts its
    docstring with `[PREVIEW]`."""
    assert PREVIEW_CLASSES
    wrong = [
        where
        for where, node in PREVIEW_CLASSES
        if not _has_decorator(node, "preview") or not _tagged(node, "[PREVIEW]")
    ]
    assert wrong == [], "Mark these @preview and start their docstring with [PREVIEW]"


def test_preview_methods_are_tagged():
    untagged = []
    for path in sorted((SRC / "api").rglob("*.py")):
        tree = ast.parse(path.read_text("utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.FunctionDef)
                and _has_decorator(node, "preview")
                and not _tagged(node, "[PREVIEW]")
            ):
                untagged.append(f"{path.relative_to(SRC)}:{node.lineno} {node.name}")
    assert untagged == [], "Start these docstrings with [PREVIEW]"


def test_no_non_vanilla_anvil_beta_packages_remain():
    for sub in ("actors", "blocks", "core", "features"):
        assert not (SRC / "beta" / sub).exists()


# region @preview, @experimental, and json_field gates


class _Probe(JsonObject):
    value: int | None = json_field(default=None)
    preview_value: int | None = json_field(default=None, preview=True)
    experimental_value: int | None = json_field(default=None, experimental=True)
    both_value: int | None = json_field(default=None, preview=True, experimental=True)


@preview
class _PreviewProbe(JsonObject):
    """[PREVIEW] A probe."""

    value: int | None = json_field(default=None)


@preview(name="probe_function")
class _NamedPreviewProbe(JsonObject):
    """[PREVIEW] A probe named after what writes it."""


@experimental
class _ExperimentalProbe(JsonObject):
    """[EXPERIMENTAL] An experimental probe."""

    value: int | None = json_field(default=None)


@preview
@experimental
class _StackedProbe(JsonObject):
    """[PREVIEW] Needs both flags."""

    value: int | None = json_field(default=None)


class _Builder:
    @classmethod
    @preview
    def make_preview(cls) -> str:
        """[PREVIEW] Makes a preview probe."""
        return "preview"

    @classmethod
    @experimental
    def make_experimental(cls) -> str:
        """[EXPERIMENTAL] Makes an experimental probe."""
        return "experimental"


def test_preview_class_is_refused_without_features_preview():
    with pytest.raises(PreviewError, match="_PreviewProbe requires Minecraft Preview"):
        _PreviewProbe(value=1).__json__()
    with pytest.raises(PreviewError, match="probe_function requires Minecraft Preview"):
        _NamedPreviewProbe().__json__()
    with config.override(_PREVIEW=True, _EXPERIMENTAL=False):
        assert _PreviewProbe(value=1).__json__() == {"value": 1}
    assert _Probe(value=1).__json__() == {"value": 1}


def test_experimental_class_is_independent_of_preview():
    with pytest.raises(ExperimentalError, match="_ExperimentalProbe is experimental"):
        _ExperimentalProbe(value=1).__json__()
    with config.override(_PREVIEW=False, _EXPERIMENTAL=True):
        assert _ExperimentalProbe(value=1).__json__() == {"value": 1}


def test_stacked_preview_and_experimental_class():
    with config.override(_PREVIEW=False, _EXPERIMENTAL=True):
        with pytest.raises(PreviewError):
            _StackedProbe(value=1).__json__()
    with config.override(_PREVIEW=True, _EXPERIMENTAL=False):
        with pytest.raises(ExperimentalError):
            _StackedProbe(value=1).__json__()
    with config.override(_PREVIEW=True, _EXPERIMENTAL=True):
        assert _StackedProbe(value=1).__json__() == {"value": 1}


def test_field_level_preview_and_experimental_gates():
    assert _Probe(value=1).__json__() == {"value": 1}

    with pytest.raises(PreviewError, match=r"_Probe\.preview_value"):
        _Probe(preview_value=2).__json__()
    with config.override(_PREVIEW=True, _EXPERIMENTAL=False):
        assert _Probe(preview_value=2).__json__() == {"preview_value": 2}

    with pytest.raises(ExperimentalError, match=r"_Probe\.experimental_value"):
        _Probe(experimental_value=3).__json__()
    with config.override(_PREVIEW=False, _EXPERIMENTAL=True):
        assert _Probe(experimental_value=3).__json__() == {"experimental_value": 3}

    with config.override(_PREVIEW=True, _EXPERIMENTAL=False):
        with pytest.raises(ExperimentalError, match=r"_Probe\.both_value"):
            _Probe(both_value=4).__json__()
    with config.override(_PREVIEW=True, _EXPERIMENTAL=True):
        assert _Probe(both_value=4).__json__() == {"both_value": 4}


def test_method_decorators_keep_signature_and_docstring():
    with pytest.raises(PreviewError, match=r"_Builder\.make_preview"):
        _Builder.make_preview()
    with config.override(_PREVIEW=True, _EXPERIMENTAL=False):
        assert _Builder.make_preview() == "preview"

    with pytest.raises(ExperimentalError, match=r"_Builder\.make_experimental"):
        _Builder.make_experimental()
    with config.override(_PREVIEW=False, _EXPERIMENTAL=True):
        assert _Builder.make_experimental() == "experimental"

    assert str(inspect.signature(_Builder.make_preview)) == "() -> str"
    assert _Builder.make_preview.__doc__ == "[PREVIEW] Makes a preview probe."
    assert is_preview(_PreviewProbe) and is_preview(_Builder.make_preview)
    assert is_experimental(_ExperimentalProbe) and is_experimental(
        _Builder.make_experimental
    )
    assert not is_preview(_Probe) and not is_experimental(_Probe)


def test_a_preview_field_on_public_part_refuses_owner_without_preview():
    from anvil.api.actors.components import EntityProjectile, ProjectileImpactDamage

    projectile = EntityProjectile().set_on_hit(
        impact_damage=ProjectileImpactDamage(
            damage=4, scale_damage_with_difficulty=True
        )
    )
    with pytest.raises(
        PreviewError, match=r"ProjectileImpactDamage\.scale_damage_with_difficulty"
    ):
        projectile.__json__()
    with config.override(_PREVIEW=True):
        assert (
            projectile.__json__()["minecraft:projectile"]["on_hit"]["impact_damage"][
                "scale_damage_with_difficulty"
            ]
            is True
        )


# endregion
