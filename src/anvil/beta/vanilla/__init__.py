"""Vanilla data of Minecraft beta (preview) releases, from Mojang/bedrock-samples v1.27.0.20-preview
minus v1.26.60.5. All of it needs `features.experimental` in anvilconfig.json: a factory is
refused on call, an enum member on export.

Import it from here, e.g. `from anvil.beta.vanilla import MinecraftBetaItemTypes`.
"""

from .biomes import MinecraftBetaBiomeTypes
from .blocks import beta_vanilla_block_ids
from .effects import MinecraftBetaEffects
from .entities import beta_vanilla_entities_ids
from .factories import minecraft_beta_blocks as MinecraftBetaBlockTypes
from .factories import minecraft_beta_entities as MinecraftBetaEntityTypes
from .factories import minecraft_beta_items as MinecraftBetaItemTypes
from .items import MinecraftBetaItemTags, beta_vanilla_items_ids

__all__ = [
    "MinecraftBetaBiomeTypes",
    "MinecraftBetaBlockTypes",
    "MinecraftBetaEffects",
    "MinecraftBetaEntityTypes",
    "MinecraftBetaItemTags",
    "MinecraftBetaItemTypes",
    "beta_vanilla_block_ids",
    "beta_vanilla_entities_ids",
    "beta_vanilla_items_ids",
]
