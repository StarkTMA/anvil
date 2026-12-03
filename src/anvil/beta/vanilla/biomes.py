from anvil.lib.jsonmodel.enums import BetaStrEnum


class MinecraftBetaBiomeTypes(BetaStrEnum):
    """Vanilla biome identifiers of Minecraft beta (preview) releases. They need
    `features.experimental` in anvilconfig.json."""

    IceCaves = "minecraft:ice_caves"
