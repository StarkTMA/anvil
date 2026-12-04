"""Block components of Minecraft beta (preview) releases. Each needs `features.experimental`
in anvilconfig.json: a class is refused on export.

A class that shares its name with one of `anvil.api.blocks.components` either extends it,
taking every argument of the public class with its docstring listing only what it adds, or
writes the same component in its beta form and clashes with it.
"""

from typing import TYPE_CHECKING, Annotated, Literal

from anvil.api.blocks.components import (
    BlockDestructibleByMining as _BlockDestructibleByMining,
)
from anvil.api.blocks.components import BlockEntity as _BlockEntity
from anvil.api.blocks.components import BlockFlammable as _BlockFlammable
from anvil.lib.jsonmodel import (
    InRange,
    JsonComponent,
    JsonObject,
    JsonValueComponent,
    Length,
    beta,
    json_field,
)
from anvil.lib.translator import AnvilTranslator

if TYPE_CHECKING:
    from anvil.api.blocks.server import BlockServer

__all__ = [
    "BlockClimbable",
    "BlockDestructibleByMining",
    "BlockEnchantmentPowerTransmitter",
    "BlockEntity",
    "BlockEntityContainer",
    "BlockFlammable",
    "BlockJukeBoxPlaylistSource",
    "BlockNeighborChange",
    "BlockVibrationProperties",
]


@beta
class BlockEntityContainer(JsonObject):
    """[BETA] The inventory of a block entity.

    Args:
        slot_count (int): The number of slots, from 1 to 54.
        show_ui_on_interaction (bool, optional): Determines whether interacting with this block opens its container UI. Defaults to true. When false, normal block interaction events can run instead.
        title (str, optional): The title shown on the container, 1 to 256 characters. Anvil adds it to the language file under a key made from the block identifier. Leaving it out leaves the heading blank.
    """

    slot_count: Annotated[int, InRange(1, 54)] = json_field()
    show_ui_on_interaction: bool | None = json_field(default=None)
    title: Annotated[str, Length(1, 256)] | None = json_field(default=None)


@beta
class BlockEnchantmentPowerTransmitter(JsonValueComponent):
    """[BETA] Whether the block transmits enchantment power. When true and the block sits
    in the 1 block gap between an enchanting table and a bookshelf, the table stays powered by
    the bookshelf.

    Args:
        value (bool, optional): Whether the block transmits enchantment power. Defaults to True.
    """

    identifier = "minecraft:enchantment_power_transmitter"

    value: bool = json_field(default=True)


@beta
class BlockEntity(_BlockEntity):
    """[BETA] `minecraft:block_entity` with the options of Minecraft beta (preview) releases:
    an inventory and entity storage.

    Args:
        container (BlockEntityContainer, optional): An inventory. Set it with `set_container`.
        entity_storage (bool, optional): Whether scripts can store serialized entities in the block. Game default false.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/blockreference/examples/blockcomponents/minecraftblock_block_entity)
    """

    container: BlockEntityContainer | None = json_field(default=None)
    entity_storage: bool | None = json_field(default=None)

    def set_container(
        self,
        *,
        slot_count: int,
        title: str | None = None,
        show_ui_on_interaction: bool | None = None,
    ) -> "BlockEntity":
        """Gives the block an inventory.

        Args:
            slot_count (int): The number of slots, from 1 to 54.
            title (str, optional): The title shown on the container, 1 to 256 characters. Anvil adds it to the language file under a key made from the block identifier. Leaving it out leaves the heading blank.
            show_ui_on_interaction (bool, optional): Whether interacting with the block opens its container UI. When false, normal block interaction events run instead. Game default true.
        """
        self.container = BlockEntityContainer(
            slot_count=slot_count,
            title=title,
            show_ui_on_interaction=show_ui_on_interaction,
        )
        return self

    def __prepare_export__(self, owner: "BlockServer", *, root: bool = True) -> None:
        """Adds the container title to the language file under
        `tile.<identifier>.container_title` for the root, and
        `tile.<identifier>.<name>.container_title` for a permutation, then writes the key.
        """
        if self.container is None or self.container.title is None:
            return
        prefix = f"tile.{owner.identifier}"
        if self.container.title.startswith(f"{prefix}."):
            return
        if root:
            key = f"{prefix}.container_title"
            AnvilTranslator().add_localization_entry(key, self.container.title)
        else:
            key = AnvilTranslator().localize(
                self.container.title, prefix=prefix, suffix="container_title"
            )
        self.container = BlockEntityContainer(
            slot_count=self.container.slot_count,
            title=key,
            show_ui_on_interaction=self.container.show_ui_on_interaction,
        )


@beta
class BlockJukeBoxPlaylistSource(JsonComponent):
    """[BETA] Allows a jukebox directly below this block to use its existing container
    as a playlist source. This component is an empty object. It does not create a container
    and has no effect without one.


    """

    identifier = "minecraft:jukebox_playlist_source"


@beta
class BlockClimbable(JsonComponent):
    """[BETA] Defines the climbable properties of the block.

    Args:
        can_climb (bool): Whether an entity can climb this block when its feet share the same position as the block.
        can_hold_position_while_sneaking (bool, optional): Whether a player can stop descending and hold their position on this block by sneaking when their feet share the same position as the block. With `can_climb` false, the block cannot be climbed or descended, but a sneaking player can still stop their fall on it. Game default false.
        speed_modifier (float, optional): Scales the climbing speed on this block. Mojang plans to remove it in an upcoming preview.
    """

    identifier = "minecraft:climbable"

    can_climb: bool = json_field()
    can_hold_position_while_sneaking: bool | None = json_field(default=None)
    speed_modifier: float | None = json_field(default=None)


@beta
class BlockFlammable(_BlockFlammable):
    """[BETA] `minecraft:flammable` with the options of Minecraft beta (preview) releases.

    Args:
        infinite_burning (bool, optional): Whether fire on top of the block burns forever. Game default false.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/blockreference/examples/blockcomponents/minecraftblock_flammable)
    """

    infinite_burning: bool | None = json_field(default=None)


@beta
class BlockDestructibleByMining(_BlockDestructibleByMining):
    """[BETA] `minecraft:destructible_by_mining` with the options of Minecraft beta (preview)
    releases. Give `base_time_to_destroy` or the public `seconds_to_destroy`, not both.

    Args:
        base_time_to_destroy (int, optional): The server ticks it takes to mine the block with base equipment. Greater numbers mean longer mining times; a negative number means the block can't be mined.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/blockreference/examples/blockcomponents/minecraftblock_destructible_by_mining)
    """

    base_time_to_destroy: int | None = json_field(default=None)

    def __validate__(self) -> None:
        super().__validate__()
        if (
            self.base_time_to_destroy is not None
            and self.seconds_to_destroy is not None
        ):
            raise ValueError(
                "BlockDestructibleByMining takes base_time_to_destroy or seconds_to_destroy, not both."
            )


@beta
class BlockVibrationProperties(JsonComponent):
    """[BETA] How the block affects vibrations.

    Args:
        dampen_vibrations (bool, optional): Whether the block dampens vibrations. The game defaults to False.
        occlude_vibrations (bool, optional): Whether the block occludes vibrations. The game defaults to False.
    """

    identifier = "minecraft:vibration_properties"

    dampen_vibrations: bool | None = json_field(default=None)
    occlude_vibrations: bool | None = json_field(default=None)


@beta
class BlockNeighborChange(JsonComponent):
    """[BETA] Which neighbouring block changes trigger the neighbor change after event of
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
