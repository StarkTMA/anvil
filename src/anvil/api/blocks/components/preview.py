"""Standalone block components of Minecraft Preview releases. Everything here requires
`features.preview` in `anvilconfig.json` and is re-exported from `anvil.api.blocks.components`.
"""

from typing import Annotated, Literal

from anvil.lib.jsonmodel import (
    JsonComponent,
    JsonValueComponent,
    Length,
    json_field,
    preview,
)

__all__ = [
    "BlockClimbable",
    "BlockEnchantmentPowerTransmitter",
    "BlockJukeBoxPlaylistSource",
    "BlockNeighborChange",
    "BlockVibrationProperties",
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


@preview
class BlockEnchantmentPowerTransmitter(JsonValueComponent):
    """[PREVIEW] Whether the block transmits enchantment power. When true and the block sits
    in the 1 block gap between an enchanting table and a bookshelf, the table stays powered by
    the bookshelf.

    Args:
        value (bool, optional): Whether the block transmits enchantment power. Defaults to True.
    """

    identifier = "minecraft:enchantment_power_transmitter"

    value: bool = json_field(default=True)


@preview
class BlockJukeBoxPlaylistSource(JsonComponent):
    """[PREVIEW] Allows a jukebox directly below this block to use its existing container
    as a playlist source. This component is an empty object. It does not create a container
    and has no effect without one.
    """

    identifier = "minecraft:jukebox_playlist_source"


@preview
class BlockNeighborChange(JsonComponent):
    """[PREVIEW] Which neighbouring block changes trigger the neighbor change after event of
    the block's custom components.

    Args:
        neighbor_directions (list["all" | "up" | "down" | "north" | "south" | "west" | "east"]): The directions to observe, 1 to 6 of them, no repeats. "all" must be used alone.
    """

    identifier = "minecraft:neighbor_change"

    neighbor_directions: Annotated[
        list[Literal["all", "up", "down", "north", "south", "west", "east"]],
        Length(1, 6),
    ] = json_field()

    def __validate__(self) -> None:
        directions = self.neighbor_directions
        if len(set(directions)) != len(directions):
            raise ValueError(
                f"BlockNeighborChange: neighbor_directions {directions} repeats a direction."
            )
        if "all" in directions and len(directions) > 1:
            raise ValueError(
                "BlockNeighborChange: 'all' must be used alone in neighbor_directions."
            )


@preview
class BlockVibrationProperties(JsonComponent):
    """[PREVIEW] How the block affects vibrations.

    Args:
        dampen_vibrations (bool, optional): Whether the block dampens vibrations. The game defaults to False.
        occlude_vibrations (bool, optional): Whether the block occludes vibrations. The game defaults to False.
    """

    identifier = "minecraft:vibration_properties"

    dampen_vibrations: bool | None = json_field(default=None)
    occlude_vibrations: bool | None = json_field(default=None)
