from anvil.lib.jsonmodel.enums import BetaStrEnum


class MinecraftBetaItemTags(BetaStrEnum):
    """Vanilla item tags of Minecraft beta (preview) releases. They need
    `features.experimental` in anvilconfig.json."""

    SulfurCubeArchetypeSlowBouncy = "minecraft:sulfur_cube_archetype_slow_bouncy"
    SulfurCubeArchetypeHot = "minecraft:sulfur_cube_archetype_hot"
    SulfurCubeArchetypeCold = "minecraft:sulfur_cube_archetype_cold"


def beta_vanilla_items_ids() -> list[str]:
    """The vanilla item ids of Minecraft beta (preview) releases. They need
    `features.experimental` in anvilconfig.json."""
    return [
        "minecraft:brittle_ice",
        "minecraft:calcite_pillar",
        "minecraft:calcite_slab",
        "minecraft:calcite_stairs",
        "minecraft:calcite_wall",
        "minecraft:chiseled_packed_ice",
        "minecraft:chiseled_soulshale",
        "minecraft:frostbite_spawn_egg",
        "minecraft:ice_ball",
        "minecraft:ice_crystal",
        "minecraft:icicle",
        "minecraft:music_disc_flurry",
        "minecraft:packed_ice_brick_slab",
        "minecraft:packed_ice_brick_stairs",
        "minecraft:packed_ice_brick_wall",
        "minecraft:packed_ice_bricks",
        "minecraft:polished_calcite",
        "minecraft:polished_calcite_brick_slab",
        "minecraft:polished_calcite_brick_stairs",
        "minecraft:polished_calcite_brick_wall",
        "minecraft:polished_calcite_bricks",
        "minecraft:polished_calcite_slab",
        "minecraft:polished_calcite_stairs",
        "minecraft:polished_calcite_wall",
        "minecraft:snow_brick_slab",
        "minecraft:snow_brick_stairs",
        "minecraft:snow_brick_wall",
        "minecraft:snow_bricks",
    ]
