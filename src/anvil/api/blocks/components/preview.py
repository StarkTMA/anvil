"""Standalone block components of Minecraft Preview releases. Everything here requires
`features.preview` in `anvilconfig.json` and is re-exported from `anvil.api.blocks.components`.
"""

from anvil.lib.jsonmodel import (
    JsonComponent,
    json_field,
    preview,
)

__all__ = [
    "BlockClimbable",
]


@preview
class BlockClimbable(JsonComponent):
    """[PREVIEW] Defines the climbable properties of the block.

    Args:
        can_climb (bool): Whether an entity can climb this block when its feet share the same position as the block.
        can_hold_position_while_sneaking (bool, optional): Whether a player can stop descending and hold their position on this block by sneaking when their feet share the same position as the block. With `can_climb` false, the block cannot be climbed or descended, but a sneaking player can still stop their fall on it. Game default false.
        speed_modifier (float, optional): Scales the climbing speed on this block. Mojang plans to remove it in an upcoming preview.
    """

    identifier = "minecraft:climbable"

    can_climb: bool = json_field()
    can_hold_position_while_sneaking: bool | None = json_field(default=None)
    speed_modifier: float | None = json_field(default=None)
