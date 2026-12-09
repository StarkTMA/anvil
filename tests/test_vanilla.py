import pytest

from anvil.api.actors.entity import Entity
from anvil.api.blocks.blocks import Block
from anvil.api.items.items import Item
from anvil.api.vanilla import (
    MinecraftBiomeTags,
    MinecraftBiomeTypes,
    MinecraftBlockTypes,
    MinecraftEffects,
    MinecraftEntityTypes,
    MinecraftItemTags,
    MinecraftItemTypes,
)
from anvil.lib import config
from anvil.lib.jsonmodel import ItemId


def test_1_26_70_deep_freeze_vanilla_content_available_on_release():
    from anvil.api.actors.components import EntityMobEffectImmunity
    from anvil.api.core.filters import Filter
    from anvil.api.items.components import ItemTags

    with config.override(_PREVIEW=False, _EXPERIMENTAL=False):
        # Blocks and block states graduated in 1.26.70
        assert MinecraftBlockTypes.Icicle(hanging=True).states == {"hanging": True}
        assert MinecraftBlockTypes.IceCrystal() == "minecraft:ice_crystal"
        assert MinecraftBlockTypes.BrittleIce(age=3).states == {"age": 3}
        assert MinecraftBlockTypes.PoweredRepeater(locked=True).states == {
            "locked": True
        }
        assert MinecraftBlockTypes.PoweredRepeater(repeater_delay=1).states == {
            "repeater_delay": 1
        }
        assert MinecraftBlockTypes.UnpoweredRepeater(locked=True).states == {
            "locked": True
        }
        assert MinecraftBlockTypes.Scaffolding(bottom=True).states == {"bottom": True}
        assert MinecraftBlockTypes.PackedIceBricks() == "minecraft:packed_ice_bricks"
        assert (
            MinecraftBlockTypes.ChiseledPackedIce() == "minecraft:chiseled_packed_ice"
        )
        assert MinecraftBlockTypes.PackedIceBrickSlab(
            minecraft_vertical_half="top"
        ).states == {"minecraft:vertical_half": "top"}
        assert MinecraftBlockTypes.PackedIceBrickStairs(
            minecraft_corner="inner_left", weirdo_direction=2
        ).states == {"minecraft:corner": "inner_left", "weirdo_direction": 2}
        assert MinecraftBlockTypes.PackedIceBrickWall(wall_post_bit=True).states == {
            "wall_post_bit": True
        }
        assert MinecraftBlockTypes.SnowBricks() == "minecraft:snow_bricks"
        assert MinecraftBlockTypes.SnowBrickSlab(
            minecraft_vertical_half="bottom"
        ).states == {"minecraft:vertical_half": "bottom"}
        assert MinecraftBlockTypes.SnowBrickWall(wall_post_bit=False).states == {
            "wall_post_bit": False
        }
        assert MinecraftBlockTypes.PolishedCalcite() == "minecraft:polished_calcite"
        assert MinecraftBlockTypes.ChiseledSoulshale() == "minecraft:chiseled_soulshale"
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
        assert not hasattr(MinecraftBlockTypes, "DiscPress")

        # Items, entities, biomes, effects, and tags graduated in 1.26.70
        assert MinecraftItemTypes.IceBall() == "minecraft:ice_ball"
        assert MinecraftItemTypes.IceCrystal() == "minecraft:ice_crystal"
        assert MinecraftItemTypes.Icicle() == "minecraft:icicle"
        assert MinecraftItemTypes.BrittleIce() == "minecraft:brittle_ice"
        assert MinecraftItemTypes.FrostbiteSpawnEgg() == "minecraft:frostbite_spawn_egg"
        assert MinecraftItemTypes.MusicDiscFlurry() == "minecraft:music_disc_flurry"
        assert (
            MinecraftItemTypes.PackedIceBrickWall() == "minecraft:packed_ice_brick_wall"
        )
        assert MinecraftItemTypes.SnowBrickStairs() == "minecraft:snow_brick_stairs"
        assert MinecraftItemTypes.ChiseledSoulshale() == "minecraft:chiseled_soulshale"
        assert MinecraftItemTypes.CalciteWall() == "minecraft:calcite_wall"
        assert (
            MinecraftItemTypes.PolishedCalciteBricks()
            == "minecraft:polished_calcite_bricks"
        )
        assert MinecraftEntityTypes.Frostbite() == "minecraft:frostbite"
        assert MinecraftBiomeTypes.IceCaves == "minecraft:ice_caves"
        assert MinecraftBiomeTags.IceCaves == "ice_caves"
        assert Filter.is_biome(MinecraftBiomeTypes.IceCaves)
        assert Filter.has_mob_effect(MinecraftEffects.Freezing).value == "freezing"
        assert (
            EntityMobEffectImmunity()
            .add_mob_effects(MinecraftEffects.Freezing)
            .__json__()
            == {"minecraft:mob_effect_immunity": {"mob_effects": ["minecraft:freezing"]}}
        )
        assert ItemTags(
            tags=[
                MinecraftItemTags.Arrow,
                MinecraftItemTags.SulfurCubeArchetypeHot,
                MinecraftItemTags.SulfurCubeArchetypeCold,
                MinecraftItemTags.SulfurCubeArchetypeSlowBouncy,
                MinecraftItemTags.MushroomsForStew,
            ]
        ).__json__() == {
            "minecraft:tags": {
                "tags": [
                    "minecraft:arrow",
                    "minecraft:sulfur_cube_archetype_hot",
                    "minecraft:sulfur_cube_archetype_cold",
                    "minecraft:sulfur_cube_archetype_slow_bouncy",
                    "minecraft:mushrooms_for_stew",
                ]
            }
        }
        ItemId.validate("item", MinecraftItemTypes.IceBall())

        with pytest.raises(ValueError):
            EntityMobEffectImmunity().add_mob_effects("freezing").__json__()
        with pytest.raises(ValueError):
            Filter.has_mob_effect("poison")


def test_1_26_70_deep_freeze_vanilla_objects_available_on_release():
    with config.override(_TARGET="world", _PREVIEW=False):
        Entity("frostbite", is_vanilla=True)
        Block("icicle", is_vanilla=True)
        Item("ice_ball", is_vanilla=True)


def test_vanilla_factories_block_state_keys_validation_and_casing():
    from anvil.api.vanilla.factories.minecraft_blocks import BlockStateKeys

    assert BlockStateKeys.MinecraftCardinalDirection == "minecraft:cardinal_direction"
    assert BlockStateKeys.Age == "age"
    assert MinecraftBlockTypes.BlockStateKeys is BlockStateKeys

    with pytest.raises(ValueError, match="Unknown vanilla block state"):
        MinecraftBlockTypes.AcaciaDoor(not_a_real_state=True)

    with pytest.raises(AttributeError):
        _ = MinecraftBlockTypes.stone
    with pytest.raises(AttributeError):
        _ = MinecraftEntityTypes.zombie
    with pytest.raises(AttributeError):
        _ = MinecraftItemTypes.apple

