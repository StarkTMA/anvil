from anvil.lib.jsonmodel.enums import BetaStrEnum


class MinecraftBetaEffects(BetaStrEnum):
    """Vanilla effect identifiers of Minecraft beta (preview) releases. They need
    `features.experimental` in anvilconfig.json."""

    Freezing = "minecraft:freezing"
