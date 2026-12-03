"""`anvil.beta` holds what only Minecraft beta (preview) releases support, and every piece of
it is refused without `features.experimental`. These tests keep that true as it grows.
"""

import ast
import inspect
from pathlib import Path

import pytest

from anvil.lib import config
from anvil.lib.config import BetaError
from anvil.lib.jsonmodel import JsonObject, beta, is_beta, json_field

SRC = Path(__file__).parent.parent / "src" / "anvil"


def _is_beta(node: ast.ClassDef | ast.FunctionDef) -> bool:
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if isinstance(target, ast.Name) and target.id == "beta":
            return True
    return False


def _tagged(node: ast.ClassDef | ast.FunctionDef) -> bool:
    return (ast.get_docstring(node) or "").startswith("[BETA]")


def _beta_classes():
    for path in sorted((SRC / "beta").rglob("*.py")):
        if "vanilla" in path.parts:
            continue  # Generated; see test_beta_vanilla_enums_are_gated
        tree = ast.parse(path.read_text("utf-8"))
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                yield f"{path.relative_to(SRC)}:{node.lineno} {node.name}", node


BETA_CLASSES = list(_beta_classes())


def test_every_beta_class_is_gated_and_tagged():
    """A beta class has `@beta`, or extends a public one with `@beta` methods only, such as
    `Filter`. Either way its docstring starts with [BETA]."""
    wrong = []
    for where, node in BETA_CLASSES:
        methods = [
            n
            for n in node.body
            if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")
        ]
        gated = _is_beta(node) or (methods and all(_is_beta(m) for m in methods))
        if not gated or not _tagged(node):
            wrong.append(where)
    assert wrong == [], "Mark these @beta and start their docstring with [BETA]"


def test_beta_vanilla_enums_are_gated():
    from enum import Enum

    from anvil.beta import vanilla
    from anvil.lib.jsonmodel.enums import BetaStrEnum

    enums = [
        value
        for value in vars(vanilla).values()
        if isinstance(value, type) and issubclass(value, Enum)
    ]
    assert enums and all(issubclass(enum, BetaStrEnum) for enum in enums)


def test_beta_methods_are_tagged():
    untagged = [
        f"{where}.{method.name}"
        for where, node in BETA_CLASSES
        for method in node.body
        if isinstance(method, ast.FunctionDef)
        and _is_beta(method)
        and not _tagged(method)
    ]
    assert untagged == [], "Start these docstrings with [BETA]"


def test_the_public_api_never_imports_beta():
    imports = []
    for path in sorted((SRC / "api").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
                "anvil.beta"
            ):
                imports.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert imports == []


# region @beta


class _Probe(JsonObject):
    value: int | None = json_field(default=None)


@beta
class _BetaProbe(JsonObject):
    """[BETA] A probe."""

    value: int | None = json_field(default=None)


@beta(name="probe_function")
class _NamedBetaProbe(JsonObject):
    """[BETA] A probe named after what writes it."""


class _Builder:
    @classmethod
    @beta
    def make(cls) -> str:
        """[BETA] Makes a probe."""
        return "made"


def test_beta_class_is_refused_on_export_without_experimental():
    with pytest.raises(BetaError, match="_BetaProbe is experimental"):
        _BetaProbe(value=1).__json__()
    with pytest.raises(BetaError, match="probe_function is experimental"):
        _NamedBetaProbe().__json__()
    with config.override(_PREVIEW=True, _EXPERIMENTAL=True):
        assert _BetaProbe(value=1).__json__() == {"value": 1}
    assert _Probe(value=1).__json__() == {"value": 1}


def test_beta_method_is_refused_on_call_without_experimental():
    with pytest.raises(BetaError, match=r"_Builder\.make is experimental"):
        _Builder.make()
    with config.override(_PREVIEW=True, _EXPERIMENTAL=True):
        assert _Builder.make() == "made"


def test_beta_keeps_the_signature_and_docstring():
    assert str(inspect.signature(_Builder.make)) == "() -> str"
    assert _Builder.make.__doc__ == "[BETA] Makes a probe."
    assert is_beta(_BetaProbe) and is_beta(_Builder.make) and not is_beta(_Probe)


def test_a_beta_part_refuses_its_public_owner():
    """A beta subclass passed where the public class is expected is still refused."""
    from anvil.api.actors.components import EntityProjectile
    from anvil.beta.actors.components import ProjectileImpactDamage

    projectile = EntityProjectile().set_on_hit(
        impact_damage=ProjectileImpactDamage(damage=4)
    )
    with pytest.raises(BetaError, match="ProjectileImpactDamage is experimental"):
        projectile.__json__()


# endregion
