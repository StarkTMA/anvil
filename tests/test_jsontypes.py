"""Tests for anvil/lib/jsonmodel/jsontypes.py and the annotation walker."""

from enum import StrEnum
from typing import Annotated, Literal

import pytest

from anvil.api.blocks.blocks import Block
from anvil.api.blocks.descriptor import BlockDescriptor
from anvil.api.core.components import EventTrigger
from anvil.lib.jsonmodel import (
    AsIdentifier,
    BlockObject,
    Bounds,
    Chance,
    EffectName,
    ExpandFaces,
    FitToFrame,
    Hex,
    Identifier,
    IndexInto,
    InRange,
    ItemObject,
    JsonObject,
    JsonValue,
    Kept,
    KeptObject,
    Keyed,
    KeyFramed,
    KeyFramedColor,
    Length,
    MetersPerSecond,
    MinMax,
    NonNegative,
    Ordered,
    Pairs,
    Positive,
    PropertyName,
    RangeMinMax,
    RGBAColor,
    ShortTag,
    Trigger,
    Unique,
    Wrapped,
    XpRange,
    YesNo,
    json_field,
)
from anvil.lib.jsonmodel.types import RGB, RGB255, RGBA, RGBA255, HexRGB, HexRGBA

type Color = HexRGB | HexRGBA | RGB | RGBA | RGB255 | RGBA255


class _Mode(StrEnum):
    Fast = "fast"
    Slow = "slow"


class _Part(JsonObject):
    name: str = json_field(exclude=True)
    size: int = json_field(default=1)


class _Flag(JsonValue):
    name: str = json_field(exclude=True)
    on: bool = json_field()


def _json(cls, **fields):
    return cls(**fields).__json__()


def _refused(error, cls, **fields):
    with pytest.raises(error):
        cls(**fields).__json__()


# region The walker


def test_plain_types_are_checked():
    class _Plain(JsonObject):
        flag: bool | None = json_field(default=None)
        count: int | None = json_field(default=None)
        speed: float | None = json_field(default=None)
        name: str | None = json_field(default=None)

    assert _json(_Plain, speed=2, count=3) == {"speed": 2, "count": 3}
    _refused(TypeError, _Plain, count=True)
    _refused(TypeError, _Plain, count=1.5)
    _refused(TypeError, _Plain, speed=False)
    _refused(TypeError, _Plain, flag=1)
    _refused(TypeError, _Plain, name=3)


def test_literals_enums_and_unions():
    class _Choice(JsonObject):
        mode: _Mode | None = json_field(default=None)
        side: Literal["left", "right"] | None = json_field(default=None)
        fast: Literal[_Mode.Fast] | None = json_field(default=None)
        either: int | Literal["infinite"] | None = json_field(default=None)

    assert _json(_Choice, mode="slow", side="left", fast="fast", either=3) == {
        "mode": "slow",
        "side": "left",
        "fast": "fast",
        "either": 3,
    }
    assert _json(_Choice, either="infinite") == {"either": "infinite"}
    _refused(ValueError, _Choice, mode="medium")
    _refused(TypeError, _Choice, mode=3)
    _refused(ValueError, _Choice, side="up")
    _refused(ValueError, _Choice, fast=_Mode.Slow)
    _refused(ValueError, _Choice, either="forever")
    _refused(TypeError, _Choice, either=1.5)


def test_lists_tuples_and_parts():
    class _Shapes(JsonObject):
        offset: tuple[float, float, float] | None = json_field(default=None)
        names: list[str] | None = json_field(default=None)
        parts: list[_Part] | None = json_field(default=None)

    assert _json(_Shapes, offset=(1, 2, 3), names=("a",), parts=[_Part(name="x")]) == {
        "offset": [1, 2, 3],
        "names": ["a"],
        "parts": [{"size": 1}],
    }
    _refused(ValueError, _Shapes, offset=(1, 2))
    _refused(TypeError, _Shapes, offset=(1, 2, "3"))
    _refused(TypeError, _Shapes, names=["a", 1])
    _refused(TypeError, _Shapes, parts=[_Flag(name="x", on=True)])


def test_aliases_and_string_annotations():
    class _Late(JsonObject):
        color: Color | None = json_field(default=None)
        on_hit: "EventTrigger | None" = json_field(default=None)

    assert _json(_Late, color="#fff", on_hit=EventTrigger(event="hit")) == {
        "color": "#fff",
        "on_hit": {"event": "test:hit"},
    }
    _refused(TypeError, _Late, color=3)
    _refused(TypeError, _Late, on_hit="hit")


def test_metadata_on_one_arm_of_a_union():
    class _Tint(JsonObject):
        color: (
            Annotated[Literal["birch", "evergreen"], Wrapped("color_map")]
            | Annotated[Color, Hex]
        ) = json_field()

    assert _json(_Tint, color="birch") == {"color": {"color_map": "birch"}}
    assert _json(_Tint, color=(1.0, 0.0, 0.0)) == {"color": "#ff0000"}


def test_internal_state_is_not_checked():
    class _Stateful(JsonObject):
        _cache: int | None = json_field(default=None, init=False, exclude=True)

        def warm(self) -> "_Stateful":
            self._cache = "not an int"
            return self

    assert _Stateful().warm().__json__() == {}


# endregion

# region Constraints


def test_in_range():
    class _Ranged(JsonObject):
        chance: Annotated[float, Chance] | None = json_field(default=None)
        count: Annotated[int, NonNegative] | None = json_field(default=None)
        speed: Annotated[float, Positive] | None = json_field(default=None)
        pair: Annotated[tuple[int, int], InRange(0, 10)] | None = json_field(
            default=None
        )

    assert _json(_Ranged, chance=1, count=0, speed=0.1, pair=(0, 10))
    _refused(ValueError, _Ranged, chance=1.5)
    _refused(ValueError, _Ranged, count=-1)
    _refused(ValueError, _Ranged, speed=0)
    with pytest.raises(ValueError, match=r"pair\[1\]"):
        _Ranged(pair=(0, 11)).__json__()


def test_length_unique_and_ordered():
    class _Sized(JsonObject):
        tags: Annotated[list[Annotated[str, ShortTag]], Length(maximum=2)] | None = (
            json_field(default=None)
        )
        parts: Annotated[list[_Part], Unique("name")] | None = json_field(default=None)
        span: Annotated[tuple[int, int], Ordered] | None = json_field(default=None)

    assert _json(
        _Sized, tags=["a"], parts=[_Part(name="a"), _Part(name="b")], span=(1, 1)
    )
    _refused(ValueError, _Sized, tags=["a", "b", "c"])
    with pytest.raises(ValueError, match="64 characters"):
        _Sized(tags=["a" * 65]).__json__()
    with pytest.raises(ValueError, match="more than one"):
        _Sized(parts=[_Part(name="a"), _Part(name="a")]).__json__()
    with pytest.raises(ValueError, match="greater than its maximum"):
        _Sized(span=(2, 1)).__json__()


# endregion

# region Shapes


def test_bounds():
    class _Ranges(JsonObject):
        damage: Annotated[float | tuple[float, float], MinMax] | None = json_field(
            default=None
        )
        value: Annotated[int | tuple[int, int], RangeMinMax] | None = json_field(
            default=None
        )
        xp: Annotated[int | tuple[int, int], XpRange] | None = json_field(default=None)
        span: Annotated[tuple[int, int], Bounds("low", "high")] | None = json_field(
            default=None
        )

    assert _json(_Ranges, damage=(4, 2), value=3, xp=5, span=(1, 2)) == {
        "damage": {"min": 2, "max": 4},
        "value": 3,
        "xp": {"minXP": 5, "maxXP": 5},
        "span": {"low": 1, "high": 2},
    }


def test_triggers_and_kept_parts():
    class _Events(JsonObject):
        on_hit: Annotated[EventTrigger | str, Trigger] | None = json_field(default=None)
        part: Annotated[_Part, Kept] | None = json_field(default=None)
        switch: Annotated[bool, Kept] | None = json_field(default=None)

    exported = _json(_Events, on_hit="explode", part=_Part(name="x"), switch=True)
    assert exported["on_hit"] == {"event": "test:explode", "target": "self"}
    assert isinstance(exported["part"], KeptObject) and exported["part"] == {"size": 1}
    assert isinstance(exported["switch"], KeptObject) and exported["switch"] == {}
    assert _json(_Events, switch=False) == {"switch": None}


def test_keyed_wrapped_and_object_shapes():
    class _Shaped(JsonObject):
        flags: Annotated[list[_Flag], Keyed("name")] | None = json_field(default=None)
        skins: list[Annotated[int, Wrapped("variant")]] | None = json_field(
            default=None
        )
        items: list[Annotated[str, ItemObject]] | None = json_field(default=None)
        block: Annotated[str | Block | BlockDescriptor, BlockObject] | None = (
            json_field(default=None)
        )
        pairs: Annotated[list[tuple[str, str]], Pairs] | None = json_field(default=None)

    exported = _json(
        _Shaped,
        flags=[_Flag(name="head", on=False)],
        skins=[0, 1],
        items=["minecraft:apple"],
        block=Identifier.parse("minecraft:stone", vanilla=True),
        pairs=[("minecraft:cow", "minecraft:mooshroom")],
    )
    assert exported == {
        "flags": {"head": False},
        "skins": [{"variant": 0}, {"variant": 1}],
        "items": [{"item": "minecraft:apple"}],
        "block": {"name": "minecraft:stone"},
        "pairs": {"minecraft:cow": "minecraft:mooshroom"},
    }
    with pytest.raises(ValueError, match="more than one"):
        _Shaped(flags=[_Flag(name="a", on=True), _Flag(name="a", on=False)]).__json__()


def test_value_formats():
    class _Formats(JsonObject):
        tint: Annotated[Color, Hex] | None = json_field(default=None)
        potion: Annotated[Color, RGBAColor] | None = json_field(default=None)
        effect: Annotated[str, EffectName] | None = json_field(default=None)
        speed: (
            Annotated[float | tuple[float, float], MetersPerSecond(2), RangeMinMax]
            | None
        ) = json_field(default=None)
        anchor: Annotated[Literal[0, 1], IndexInto(("origin", "eye"))] | None = (
            json_field(default=None)
        )
        hurts: Annotated[bool, YesNo] | Literal["no_but_side_effects_apply"] | None = (
            json_field(default=None)
        )
        frame: Annotated[bool, FitToFrame] | None = json_field(default=None)
        name: Annotated[str, AsIdentifier] | None = json_field(default=None)

    assert _json(
        _Formats,
        tint=(255, 0, 0),
        potion="#ff0000",
        effect="minecraft:speed",
        speed=(4, 16),
        anchor=1,
        hurts=False,
        frame=True,
        name="fog",
    ) == {
        "tint": "#ff0000",
        "potion": [1.0, 0.0, 0.0, 1.0],
        "effect": "speed",
        "speed": {"range_min": 0.3, "range_max": 0.61},
        "anchor": "eye",
        "hurts": "no",
        "frame": {},
        "name": "fog",
    }


def test_faces_and_project_names(monkeypatch):
    from anvil.lib import config
    from anvil.lib.jsonmodel.enums import BlockFaceValues

    class _Named(JsonObject):
        faces: Annotated[list[BlockFaceValues], ExpandFaces] | None = json_field(
            default=None
        )
        properties: list[Annotated[str, PropertyName]] | None = json_field(default=None)

    with config.override(NAMESPACE="proj"):
        exported = _json(
            _Named, faces=[BlockFaceValues.Side], properties=["size", "minecraft:x"]
        )
    assert exported == {
        "faces": ["north", "south", "east", "west"],
        "properties": ["proj:size", "minecraft:x"],
    }


def test_fit_to_frame_survives_normalization():
    from anvil.lib.lib import AnvilIO

    class _Gui(JsonObject):
        fit_to_frame: Annotated[bool, FitToFrame] | None = json_field(default=None)

    exported = _json(_Gui, fit_to_frame=True)
    assert isinstance(exported["fit_to_frame"], KeptObject)
    assert AnvilIO._normalize_json_like(exported) == {"fit_to_frame": {}}
    assert AnvilIO._normalize_json_like(_json(_Gui, fit_to_frame=False)) == {
        "fit_to_frame": False
    }


def test_keyframed_validation_and_encoding():
    class _Animated(JsonObject):
        strength: (
            Annotated[float | list[tuple[float, float]], KeyFramed(0, 5)] | None
        ) = json_field(default=None)
        tint: Annotated[Color | list[tuple[float, Color]], KeyFramedColor] | None = (
            json_field(default=None)
        )

    assert _json(
        _Animated,
        strength=[(0.0, 1.0), (1.0, 4.0)],
        tint=[(0.0, "#FF0000"), (0.5, (255, 255, 0))],
    ) == {
        "strength": {"0.0": 1.0, "1.0": 4.0},
        "tint": {"0.0": "#ff0000", "0.5": [255, 255, 0]},
    }
    assert _json(_Animated, strength=2.5, tint="#00FF00") == {
        "strength": 2.5,
        "tint": "#00ff00",
    }
    with pytest.raises(ValueError, match="strength"):
        _Animated(strength=[]).__json__()
    with pytest.raises(ValueError, match="strength"):
        _Animated(strength=()).__json__()
    with pytest.raises(ValueError, match="tint"):
        _Animated(tint=[]).__json__()
    with pytest.raises(ValueError, match=r"strength\[0\] time"):
        _Animated(strength=[(1.5, 1.0)]).__json__()
    with pytest.raises(ValueError, match=r"strength\[0\] value"):
        _Animated(strength=[(0.5, 6.0)]).__json__()


def test_meters_per_second_rejects_negative_and_bounds_schema():
    class _Mover(JsonObject):
        speed: Annotated[float | tuple[float, float], MetersPerSecond(2)] = json_field()

    with pytest.raises(ValueError, match="speed"):
        _Mover(speed=-1.0).__json__()
    with pytest.raises(ValueError, match=r"speed\[1\]"):
        _Mover(speed=(1.0, -2.0)).__json__()
    schema = _Mover.__schema__()["properties"]["speed"]
    assert schema["anyOf"][0]["minimum"] == 0


def test_uninstantiated_jsontype_class_is_refused():
    class _Bad(JsonObject):
        value: Annotated[int, InRange] = json_field()

    with pytest.raises(TypeError, match="must be instantiated"):
        _Bad(value=1).__json__()


def test_checked_composes_check_schema():
    from anvil.lib.jsonmodel.jsontypes import _Checked

    bounded_wrap = _Checked(NonNegative, Wrapped("count"))

    class _Box(JsonObject):
        item: Annotated[int, bounded_wrap] = json_field()

    prop = _Box.__schema__()["properties"]["item"]
    assert prop["properties"]["count"] == {"type": "integer", "minimum": 0}


def test_fixed_tuple_decode_checks_length():
    class _Vec(JsonObject):
        pos: tuple[float, float, float] = json_field()

    assert _Vec.__from_json__({"pos": [1, 2, 3]}).pos == (1, 2, 3)
    with pytest.raises(ValueError, match="Expected 3 items"):
        _Vec.__from_json__({"pos": [1, 2]})


def test_unified_identifier_resolution_for_properties_and_states():
    from anvil.api.actors.server import EntityServer
    from anvil.api.blocks.components import NWayVisualRotation
    from anvil.api.blocks.server import BlockServer
    from anvil.api.core.filters import Filter
    from anvil.api.logic.molang import Query
    from anvil.lib import config
    from anvil.lib.jsonmodel.enums import PlacementDirectionTrait

    with config.override(NAMESPACE="proj"):
        assert Identifier.resolve("size") == "proj:size"
        assert Identifier.resolve("proj:size") == "proj:size"
        assert Identifier.resolve("minecraft:size") == "minecraft:size"
        with pytest.raises(ValueError, match="Invalid namespace"):
            Identifier.resolve("other:size")
        with pytest.raises(ValueError, match="Invalid namespace"):
            Identifier.resolve("minecraft:size", allow_vanilla=False)

        assert str(Query.Property("stage")) == "q.property('proj:stage')"
        assert str(Query.Property("proj:stage")) == "q.property('proj:stage')"
        assert (
            str(Query.HasProperty("minecraft:has_nectar"))
            == "q.has_property('minecraft:has_nectar')"
        )
        assert str(Query.BlockState("open")) == "q.block_state('proj:open')"
        assert str(Query.BlockState("proj:open")) == "q.block_state('proj:open')"
        assert (
            str(Query.BlockState("minecraft:cardinal_direction"))
            == "q.block_state('minecraft:cardinal_direction')"
        )
        assert (
            str(Query.HasBlockState(PlacementDirectionTrait.CardinalDirection))
            == "q.has_block_state('minecraft:cardinal_direction')"
        )
        assert Filter.bool_property(True, "proj:lit").__export_dict__()["domain"] == (
            "proj:lit"
        )
        assert Filter.has_property("lit").__export_dict__()["value"] == "proj:lit"

        entity = EntityServer("mob")
        entity.description.add_bool_property("lit", default=False).add_bool_property(
            "proj:lit", default=True
        )
        assert [p.name for p in entity.description.properties] == ["proj:lit"]

        block = BlockServer("lamp")
        block.description.add_state("lit", [False, True]).add_state(
            "proj:lit", [True, False]
        )
        assert list(block.description.states) == ["proj:lit"]
        assert NWayVisualRotation(
            x="rotation", y="minecraft:cardinal_direction"
        ).__json__() == {"x": "proj:rotation", "y": "minecraft:cardinal_direction"}


def test_event_and_component_group_namespacing():
    from anvil.api.actors.components import EntityTransformation
    from anvil.api.actors.server import EntityServer
    from anvil.api.logic.molang import Query
    from anvil.lib import config
    from anvil.lib.jsonmodel import ComponentGroupName, EventName

    class _Refs(JsonObject):
        event: Annotated[str, EventName] = json_field()
        group: Annotated[str, ComponentGroupName] = json_field()

    with config.override(NAMESPACE="proj"):
        assert _json(_Refs, event="explode", group="adult") == {
            "event": "proj:explode",
            "group": "proj:adult",
        }
        assert _json(
            _Refs,
            event="minecraft:entity_spawned",
            group="minecraft:adult",
        ) == {
            "event": "minecraft:entity_spawned",
            "group": "minecraft:adult",
        }
        assert _json(_Refs, event="proj:explode", group="proj:adult") == {
            "event": "proj:explode",
            "group": "proj:adult",
        }
        _refused(ValueError, _Refs, event="other:explode", group="adult")
        _refused(ValueError, _Refs, event="explode", group="other:adult")
        assert (
            str(Query.HadComponentGroup("adult"))
            == "q.had_component_group('proj:adult')"
        )
        assert (
            str(Query.HadComponentGroup("minecraft:adult"))
            == "q.had_component_group('minecraft:adult')"
        )
        assert EntityTransformation(
            into="minecraft:cow", add=["adult", "minecraft:baby"]
        ).__json__()["minecraft:transformation"]["add"] == {
            "component_groups": ["proj:adult", "minecraft:baby"]
        }

        entity = EntityServer("mob")
        group = entity.component_group("adult")
        assert group is entity.component_group("proj:adult")
        assert group.name == "proj:adult"

        event = entity.event("grow")
        assert event is entity.event("proj:grow")
        event.add_component_groups(["adult", "minecraft:baby"])
        event.remove_component_groups(["baby"])
        event.set_trigger("on_grown")
        spawned = entity.event("minecraft:entity_spawned")
        assert spawned.name == "minecraft:entity_spawned"

        exported = entity._document.__json__()["minecraft:entity"]
        assert "proj:despawn" in exported["component_groups"]
        assert "proj:adult" in exported["component_groups"]
        assert "proj:grow" in exported["events"]
        assert "minecraft:entity_spawned" in exported["events"]
        assert exported["events"]["proj:grow"] == {
            "add": {"component_groups": ["proj:adult", "minecraft:baby"]},
            "remove": {"component_groups": ["proj:baby"]},
            "trigger": "proj:on_grown",
        }


# endregion
