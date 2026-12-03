import pytest

from anvil.api.actors.entity import Entity
from anvil.api.blocks.blocks import Block
from anvil.api.items.items import Item
from anvil.beta.vanilla import MinecraftBetaBlockTypes as BetaBlockTypes
from anvil.beta.vanilla import MinecraftBetaEntityTypes as BetaEntityTypes
from anvil.beta.vanilla import MinecraftBetaItemTypes as BetaItemTypes
from anvil.api.vanilla import MinecraftBlockTypes
from anvil.lib import config
from anvil.lib.jsonmodel import ItemId


@pytest.fixture(autouse=True)
def beta_on():
    """Beta vanilla content needs `features.experimental`."""
    with config.override(_PREVIEW=True, _EXPERIMENTAL=True):
        yield


def test_beta_vanilla_factories_need_the_flag():
    assert BetaBlockTypes.Icicle(hanging=True).states == {"hanging": True}
    assert BetaBlockTypes.PoweredRepeater(locked=True).states == {"locked": True}
    with config.override(_EXPERIMENTAL=False):
        for create in (
            lambda: BetaBlockTypes.Icicle(),
            lambda: BetaItemTypes.IceBall(),
            lambda: BetaEntityTypes.Frostbite(),
            lambda: BetaBlockTypes.PoweredRepeater(locked=True),
        ):
            with pytest.raises(ValueError, match="experimental"):
                create()
        assert MinecraftBlockTypes.PoweredRepeater(repeater_delay=1).states == {
            "repeater_delay": 1
        }


def test_beta_vanilla_is_kept_apart():
    from anvil.api import vanilla

    with pytest.raises(AttributeError):
        vanilla.MinecraftBlockTypes.Icicle
    with pytest.raises(AttributeError):
        vanilla.MinecraftItemTypes.IceBall
    with pytest.raises(AttributeError):
        vanilla.MinecraftEntityTypes.Frostbite
    with pytest.raises(AttributeError):
        BetaBlockTypes.Stone
    assert not hasattr(vanilla, "MinecraftBetaBlockTypes")
    assert not hasattr(vanilla.MinecraftEffects, "Freezing")
    assert not hasattr(vanilla.MinecraftBiomeTypes, "IceCaves")
    assert not hasattr(vanilla.MinecraftItemTags, "SulfurCubeArchetypeHot")


@pytest.mark.parametrize(
    "create",
    [
        lambda: Entity("frostbite", is_vanilla=True),
        lambda: Block("icicle", is_vanilla=True),
        lambda: Item("ice_ball", is_vanilla=True),
    ],
)
def test_experimental_vanilla_objects_need_the_flag(create):
    with config.override(_TARGET="world", _EXPERIMENTAL=False):
        with pytest.raises(ValueError, match="experimental"):
            create()
    with config.override(_TARGET="world", _PREVIEW=True, _EXPERIMENTAL=True):
        create()


def test_experimental_ids_in_fields_need_the_flag():
    ice_ball = BetaItemTypes.IceBall()
    with config.override(_EXPERIMENTAL=False):
        with pytest.raises(ValueError, match="not a vanilla item"):
            ItemId.validate("item", ice_ball)
    with config.override(_PREVIEW=True, _EXPERIMENTAL=True):
        ItemId.validate("item", BetaItemTypes.IceBall())
    assert BetaEntityTypes.Frostbite() == "minecraft:frostbite"


def test_brittle_ice_lives_in_beta():
    assert BetaBlockTypes.BrittleIce(age=3).states == {"age": 3}
    assert BetaItemTypes.BrittleIce() == "minecraft:brittle_ice"


def test_packed_ice_bricks_live_in_beta():
    assert BetaBlockTypes.PackedIceBricks() == "minecraft:packed_ice_bricks"
    assert BetaBlockTypes.ChiseledPackedIce() == "minecraft:chiseled_packed_ice"
    assert BetaBlockTypes.PackedIceBrickSlab(minecraft_vertical_half="top").states == {
        "minecraft:vertical_half": "top"
    }
    assert BetaBlockTypes.PackedIceBrickStairs(
        minecraft_corner="inner_left", weirdo_direction=2
    ).states == {"minecraft:corner": "inner_left", "weirdo_direction": 2}
    assert BetaBlockTypes.PackedIceBrickWall(wall_post_bit=True).states == {
        "wall_post_bit": True
    }
    assert BetaItemTypes.PackedIceBrickWall() == "minecraft:packed_ice_brick_wall"
    with pytest.raises(AttributeError):
        MinecraftBlockTypes.DiscPress
    assert BetaBlockTypes.DiscPress(minecraft_cardinal_direction="north").states == {
        "minecraft:cardinal_direction": "north"
    }


def test_snow_bricks_live_in_beta():
    assert BetaBlockTypes.SnowBricks() == "minecraft:snow_bricks"
    assert BetaBlockTypes.SnowBrickSlab(minecraft_vertical_half="bottom").states == {
        "minecraft:vertical_half": "bottom"
    }
    assert BetaBlockTypes.SnowBrickWall(wall_post_bit=False).states == {
        "wall_post_bit": False
    }
    assert BetaItemTypes.SnowBrickStairs() == "minecraft:snow_brick_stairs"


def test_calcite_blocks_live_in_beta():
    assert BetaBlockTypes.PolishedCalcite() == "minecraft:polished_calcite"
    assert BetaBlockTypes.ChiseledSoulshale() == "minecraft:chiseled_soulshale"
    assert BetaItemTypes.ChiseledSoulshale() == "minecraft:chiseled_soulshale"
    assert BetaBlockTypes.CalcitePillar(pillar_axis="x").states == {"pillar_axis": "x"}
    assert BetaBlockTypes.CalciteSlab(minecraft_vertical_half="top").states == {
        "minecraft:vertical_half": "top"
    }
    assert BetaBlockTypes.PolishedCalciteBrickStairs(
        minecraft_corner="outer_right", weirdo_direction=1
    ).states == {"minecraft:corner": "outer_right", "weirdo_direction": 1}
    assert BetaBlockTypes.PolishedCalciteWall(wall_post_bit=True).states == {
        "wall_post_bit": True
    }
    assert BetaItemTypes.CalciteWall() == "minecraft:calcite_wall"
    assert BetaItemTypes.PolishedCalciteBricks() == "minecraft:polished_calcite_bricks"


def test_music_disc_flurry_lives_in_beta():

    assert BetaItemTypes.MusicDiscFlurry() == "minecraft:music_disc_flurry"


def test_beta_enum_values_need_the_flag():
    from anvil.api.actors.components import EntityMobEffectImmunity
    from anvil.api.core.filters import Filter
    from anvil.api.items.components import ItemTags
    from anvil.api.vanilla import MinecraftItemTags
    from anvil.beta.vanilla import (
        MinecraftBetaBiomeTypes,
        MinecraftBetaEffects,
        MinecraftBetaItemTags,
    )

    tags = ItemTags(
        tags=[MinecraftItemTags.Arrow, MinecraftBetaItemTags.SulfurCubeArchetypeHot]
    )
    assert tags.__json__() == {
        "minecraft:tags": {
            "tags": ["minecraft:arrow", "minecraft:sulfur_cube_archetype_hot"]
        }
    }
    assert Filter.is_biome(MinecraftBetaBiomeTypes.IceCaves)
    with config.override(_EXPERIMENTAL=False):
        assert MinecraftBetaBiomeTypes.IceCaves == "minecraft:ice_caves"
        assert ItemTags(tags=[MinecraftItemTags.Arrow]).__json__()
        for export in (
            lambda: tags.__json__(),
            lambda: Filter.is_biome(MinecraftBetaBiomeTypes.IceCaves),
            lambda: EntityMobEffectImmunity()
            .add_mob_effects(MinecraftBetaEffects.Freezing)
            .__json__(),
        ):
            with pytest.raises(ValueError, match="experimental"):
                export()
