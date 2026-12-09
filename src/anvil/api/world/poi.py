"""Behavior pack Points of Interest: `poi/blocks/<name>.json` (`PoiBlock`) and
`poi/tags/<name>.json` (`PoiTag`).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated, ClassVar, Self

from anvil.api.blocks.blocks import Block
from anvil.lib.config import Pack
from anvil.lib.format_versions import POI_VERSION
from anvil.lib.jsonmodel import (
    BlockId,
    Identifier,
    IdentifierObject,
    InRange,
    JsonFile,
    JsonObject,
    Namespaced,
    NonEmpty,
    json_field,
)

__all__ = ["PoiBlock", "PoiTag"]


# region Parts


class _PoiBlock(JsonObject):
    """The `minecraft:poi_block` body."""

    __required__: ClassVar[tuple[str, ...]] = ("description", "blocks")

    description: Annotated[Identifier, IdentifierObject] | None = None
    blocks: Annotated[
        list[Annotated[str | Block, BlockId, Namespaced("Block")]], NonEmpty
    ] = json_field(default_factory=list)
    tickets: Annotated[int, InRange(0, 255)] | None = json_field(default=None)
    usable_distance: Annotated[int, InRange(0, 255)] | None = json_field(default=None)
    tags: Annotated[list[str | PoiTag], Namespaced("POI Tag")] = json_field(
        default_factory=list, omit_default=True
    )

    def __validate__(self) -> None:
        if self.description is None:
            raise ValueError("The POI block has no identifier.")


class _PoiBlockFile(JsonObject):
    """The content of `poi/blocks/<name>.json`."""

    __required__: ClassVar[tuple[str, ...]] = ("format_version", "minecraft:poi_block")

    format_version: str = json_field(default=POI_VERSION, init=False)
    poi_block: _PoiBlock = json_field(
        key="minecraft:poi_block", default_factory=_PoiBlock
    )

    def set_poi_block(self, poi_block: _PoiBlock) -> None:
        self.poi_block = poi_block


class _PoiTag(JsonObject):
    """The `minecraft:poi_tag` body."""

    __required__: ClassVar[tuple[str, ...]] = ("description",)

    description: Annotated[Identifier, IdentifierObject] | None = None
    children: Annotated[list[str | PoiTag], Namespaced("POI Tag")] = json_field(
        default_factory=list, omit_default=True
    )
    parents: Annotated[list[str | PoiTag], Namespaced("POI Tag")] = json_field(
        default_factory=list, omit_default=True
    )

    def __validate__(self) -> None:
        if self.description is None:
            raise ValueError("The POI tag has no identifier.")


class _PoiTagFile(JsonObject):
    """The content of `poi/tags/<name>.json`."""

    __required__: ClassVar[tuple[str, ...]] = ("format_version", "minecraft:poi_tag")

    format_version: str = json_field(default=POI_VERSION, init=False)
    poi_tag: _PoiTag = json_field(key="minecraft:poi_tag", default_factory=_PoiTag)

    def set_poi_tag(self, poi_tag: _PoiTag) -> None:
        self.poi_tag = poi_tag


# endregion


class PoiBlock(JsonFile[_PoiBlockFile]):
    """Defines a Point of Interest (POI) type backed by one or more blocks, written to
    `poi/blocks/<name>.json` in the behavior pack.

    Select blocks that are rare or infrequent in the world so POI tracking stays light.
    Registered POI types can be located in game with `/locate poi <identifier>`.

    ```python
    from anvil.api.world.poi import PoiBlock, PoiTag

    work_station = PoiTag("work_station").queue()
    quest_board = (
        PoiBlock("quest_board", tickets=1, usable_distance=2)
        .add_blocks(["quest_board_block"])
        .add_tags([work_station])
        .queue()
    )
    ```
    """

    _extension = ".json"
    _pack = Pack.BP
    _folder = "poi/blocks"
    _object_type = "POI Block"

    def __init__(
        self,
        name: str,
        *,
        blocks: Sequence[str | Block] = (),
        tickets: int | None = None,
        usable_distance: int | None = None,
        tags: Sequence[str | PoiTag] = (),
        is_vanilla: bool = False,
    ) -> None:
        """Creates a Point of Interest block definition.

        Args:
            name (str): The POI type name (also the file name).
            blocks (Sequence[str | Block], optional): Blocks that represent this POI in the
                world. At least one block is required before export; more can be added with
                `add_blocks`.
            tickets (int, optional): Number of entities that can reserve an instance of this
                POI at once, from 0 to 255. Game default 0.
            usable_distance (int, optional): Distance in blocks from which the POI is usable,
                from 0 to 255. Game default 1.
            tags (Sequence[str | PoiTag], optional): POI tags attached to this POI type
                (e.g. `"minecraft:bee_home"` or a `PoiTag`). More can be added with `add_tags`.
            is_vanilla (bool, optional): Whether this overrides a vanilla POI definition.
                Defaults to False.
        """
        super().__init__(name, is_vanilla=is_vanilla)
        self._document.set_poi_block(
            _PoiBlock(
                description=self.identifier,
                blocks=list(blocks),
                tickets=tickets,
                usable_distance=usable_distance,
                tags=list(tags),
            )
        )

    def add_blocks(self, blocks: Sequence[str | Block]) -> Self:
        """Adds one or more blocks that represent this POI in the world.

        Args:
            blocks (Sequence[str | Block]): Block objects or block identifiers. Un-namespaced
                names use the project namespace.

        Returns:
            Self: This `PoiBlock` for chaining.
        """
        self._document.poi_block.blocks.extend(blocks)
        return self

    def add_tags(self, tags: Sequence[str | PoiTag]) -> Self:
        """Adds one or more POI tags to this POI type.

        Args:
            tags (Sequence[str | PoiTag]): `PoiTag` instances or tag identifiers (e.g.
                `"minecraft:bee_home"` or `"work_station"`). Un-namespaced names use the
                project namespace.

        Returns:
            Self: This `PoiBlock` for chaining.
        """
        self._document.poi_block.tags.extend(tags)
        return self

    def queue(self) -> Self:
        """Queues the POI block definition for export."""
        return super().queue()


class PoiTag(JsonFile[_PoiTagFile]):
    """Defines a hierarchical Point of Interest (POI) tag, written to `poi/tags/<name>.json`
    in the behavior pack.

    Child tags inherit all tags and meaning of their parent tags. Registered tags can be
    queried in game with `/locate poi <tag>`.

    ```python
    from anvil.api.world.poi import PoiTag

    village_poi = PoiTag("village_poi").queue()
    work_station = (
        PoiTag("work_station")
        .add_parents([village_poi])
        .add_children(["forge"])
        .queue()
    )
    ```
    """

    _extension = ".json"
    _pack = Pack.BP
    _folder = "poi/tags"
    _object_type = "POI Tag"

    def __init__(
        self,
        name: str,
        *,
        parents: Sequence[str | PoiTag] = (),
        children: Sequence[str | PoiTag] = (),
        is_vanilla: bool = False,
    ) -> None:
        """Creates a Point of Interest tag definition.

        Args:
            name (str): The POI tag name (also the file name).
            parents (Sequence[str | PoiTag], optional): Broader tags that this tag inherits.
                More can be added with `add_parents`.
            children (Sequence[str | PoiTag], optional): More specific tags that inherit this
                tag. More can be added with `add_children`.
            is_vanilla (bool, optional): Whether this overrides a vanilla POI tag definition.
                Defaults to False.
        """
        super().__init__(name, is_vanilla=is_vanilla)
        self._document.set_poi_tag(
            _PoiTag(
                description=self.identifier,
                parents=list(parents),
                children=list(children),
            )
        )

    def add_parents(self, tags: Sequence[str | PoiTag]) -> Self:
        """Adds broader POI tags that this tag inherits.

        Args:
            tags (Sequence[str | PoiTag]): `PoiTag` instances or tag identifiers.
                Un-namespaced names use the project namespace.

        Returns:
            Self: This `PoiTag` for chaining.
        """
        self._document.poi_tag.parents.extend(tags)
        return self

    def add_children(self, tags: Sequence[str | PoiTag]) -> Self:
        """Adds more specific POI tags that inherit this tag.

        Args:
            tags (Sequence[str | PoiTag]): `PoiTag` instances or tag identifiers.
                Un-namespaced names use the project namespace.

        Returns:
            Self: This `PoiTag` for chaining.
        """
        self._document.poi_tag.children.extend(tags)
        return self

    def queue(self) -> Self:
        """Queues the POI tag definition for export."""
        return super().queue()
