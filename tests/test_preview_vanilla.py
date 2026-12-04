import pytest

from anvil.api.actors.entity import Entity
from anvil.api.blocks.blocks import Block
from anvil.api.items.items import Item
from anvil.api.vanilla import (
    MinecraftBiomeTypes,
    MinecraftBlockTypes,
    MinecraftEffects,
    MinecraftEntityTypes,
    MinecraftItemTags,
    MinecraftItemTypes,
)
from anvil.lib import config
from anvil.lib.config import PreviewError
from anvil.lib.jsonmodel import ItemId


@pytest.fixture(autouse=True)
def preview_on():
    """Preview vanilla content requires `features.preview`."""
    with config.override(_PREVIEW=True, _EXPERIMENTAL=False):
        yield


def test_preview_vanilla_factories_need_features_preview():
    assert MinecraftBlockTypes.Icicle(hanging=True).states == {"hanging": True}
    assert MinecraftBlockTypes.PoweredRepeater(locked=True).states == {"locked": True}
    with config.override(_PREVIEW=False):
        for create in (
            lambda: MinecraftBlockTypes.Icicle(),
            lambda: MinecraftItemTypes.IceBall(),
            lambda: MinecraftEntityTypes.Frostbite(),
            lambda: MinecraftBlockTypes.PoweredRepeater(locked=True),
            lambda: MinecraftBlockTypes.Scaffolding(bottom=True),
        ):
            with pytest.raises(PreviewError, match="Preview"):
                create()
        assert MinecraftBlockTypes.PoweredRepeater(repeater_delay=1).states == {
            "repeater_delay": 1
        }
        assert MinecraftBlockTypes.Stone() == "minecraft:stone"


@pytest.mark.parametrize(
    "create",
    [
        lambda: Entity("frostbite", is_vanilla=True),
        lambda: Block("icicle", is_vanilla=True),
        lambda: Item("ice_ball", is_vanilla=True),
    ],
)
def test_preview_vanilla_objects_need_features_preview(create):
    with config.override(_TARGET="world", _PREVIEW=False):
        with pytest.raises(PreviewError, match="Preview"):
            create()
    with config.override(_TARGET="world", _PREVIEW=True):
        create()


def test_preview_ids_in_fields_need_features_preview():
    ice_ball = MinecraftItemTypes.IceBall()
    with config.override(_PREVIEW=False):
        with pytest.raises(PreviewError, match="Preview"):
            ItemId.validate("item", ice_ball)
    with config.override(_PREVIEW=True):
        ItemId.validate("item", MinecraftItemTypes.IceBall())
    assert MinecraftEntityTypes.Frostbite() == "minecraft:frostbite"


def test_brittle_ice_requires_preview():
    assert MinecraftBlockTypes.BrittleIce(age=3).states == {"age": 3}
    assert MinecraftItemTypes.BrittleIce() == "minecraft:brittle_ice"


def test_packed_ice_bricks_require_preview():
    assert MinecraftBlockTypes.PackedIceBricks() == "minecraft:packed_ice_bricks"
    assert MinecraftBlockTypes.ChiseledPackedIce() == "minecraft:chiseled_packed_ice"
    assert MinecraftBlockTypes.PackedIceBrickSlab(
        minecraft_vertical_half="top"
    ).states == {"minecraft:vertical_half": "top"}
    assert MinecraftBlockTypes.PackedIceBrickStairs(
        minecraft_corner="inner_left", weirdo_direction=2
    ).states == {"minecraft:corner": "inner_left", "weirdo_direction": 2}
    assert MinecraftBlockTypes.PackedIceBrickWall(wall_post_bit=True).states == {
        "wall_post_bit": True
    }
    assert MinecraftItemTypes.PackedIceBrickWall() == "minecraft:packed_ice_brick_wall"
    assert MinecraftBlockTypes.DiscPress(
        minecraft_cardinal_direction="north"
    ).states == {"minecraft:cardinal_direction": "north"}


def test_snow_bricks_require_preview():
    assert MinecraftBlockTypes.SnowBricks() == "minecraft:snow_bricks"
    assert MinecraftBlockTypes.SnowBrickSlab(
        minecraft_vertical_half="bottom"
    ).states == {"minecraft:vertical_half": "bottom"}
    assert MinecraftBlockTypes.SnowBrickWall(wall_post_bit=False).states == {
        "wall_post_bit": False
    }
    assert MinecraftItemTypes.SnowBrickStairs() == "minecraft:snow_brick_stairs"


def test_calcite_blocks_require_preview():
    assert MinecraftBlockTypes.PolishedCalcite() == "minecraft:polished_calcite"
    assert MinecraftBlockTypes.ChiseledSoulshale() == "minecraft:chiseled_soulshale"
    assert MinecraftItemTypes.ChiseledSoulshale() == "minecraft:chiseled_soulshale"
    assert MinecraftBlockTypes.CalcitePillar(pillar_axis="x").states == {
        "pillar_axis": "x"
    }
    assert MinecraftBlockTypes.CalciteSlab(minecraft_vertical_half="top").states == {
        "minecraft:vertical_half": "top"
    }
    assert MinecraftBlockTypes.PolishedCalciteBrickStairs(
        minecraft_corner="outer_right", weirdo_direction=1
    ).states == {"minecraft:corner": "outer_right", "weirdo_direction": 1}
    assert MinecraftBlockTypes.PolishedCalciteWall(wall_post_bit=True).states == {
        "wall_post_bit": True
    }
    assert MinecraftItemTypes.CalciteWall() == "minecraft:calcite_wall"
    assert (
        MinecraftItemTypes.PolishedCalciteBricks()
        == "minecraft:polished_calcite_bricks"
    )


def test_music_disc_flurry_requires_preview():
    assert MinecraftItemTypes.MusicDiscFlurry() == "minecraft:music_disc_flurry"


def test_preview_enum_values_need_features_preview():
    from anvil.api.actors.components import EntityMobEffectImmunity
    from anvil.api.core.filters import Filter
    from anvil.api.items.components import ItemTags

    tags = ItemTags(
        tags=[MinecraftItemTags.Arrow, MinecraftItemTags.SulfurCubeArchetypeHot]
    )
    assert tags.__json__() == {
        "minecraft:tags": {
            "tags": ["minecraft:arrow", "minecraft:sulfur_cube_archetype_hot"]
        }
    }
    assert Filter.is_biome(MinecraftBiomeTypes.IceCaves)
    assert Filter.has_mob_effect(MinecraftEffects.Freezing).value == "freezing"
    with config.override(_PREVIEW=False):
        assert MinecraftBiomeTypes.IceCaves == "minecraft:ice_caves"
        assert ItemTags(tags=[MinecraftItemTags.Arrow]).__json__()
        assert ItemTags(tags=["minecraft:arrow"]).__json__()
        assert Filter.is_biome("minecraft:plains")
        assert Filter.has_mob_effect(MinecraftEffects.Poison).value == "poison"
        assert (
            EntityMobEffectImmunity()
            .add_mob_effects(MinecraftEffects.Absorption)
            .__json__()
        )
        for export in (
            lambda: tags.__json__(),
            lambda: ItemTags(tags=["minecraft:sulfur_cube_archetype_hot"]).__json__(),
            lambda: Filter.is_biome(MinecraftBiomeTypes.IceCaves),
            lambda: Filter.is_biome("minecraft:ice_caves"),
            lambda: Filter.has_mob_effect(MinecraftEffects.Freezing),
            lambda: EntityMobEffectImmunity()
            .add_mob_effects(MinecraftEffects.Freezing)
            .__json__(),
            lambda: EntityMobEffectImmunity()
            .add_mob_effects("minecraft:freezing")
            .__json__(),
        ):
            with pytest.raises(PreviewError, match="Preview"):
                export()
        for invalid in (
            lambda: EntityMobEffectImmunity().add_mob_effects("freezing").__json__(),
            lambda: Filter.has_mob_effect("poison"),
        ):
            with pytest.raises(ValueError):
                invalid()
