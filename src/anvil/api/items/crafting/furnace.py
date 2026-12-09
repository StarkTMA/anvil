"""The `minecraft:recipe_furnace`."""

from collections.abc import Sequence
from typing import Annotated, ClassVar

from anvil.api.blocks.blocks import Block
from anvil.api.blocks.descriptor import BlockDescriptor
from anvil.api.items.crafting.recipe import _BaseRecipe, _Recipe
from anvil.api.items.items import Item
from anvil.lib.format_versions import build_version
from anvil.lib.jsonmodel import Identifier, ItemId, ItemObject, JsonObject, json_field
from anvil.lib.jsonmodel.enums import SmeltingTags


class _FurnaceRecipe(_Recipe):
    """The `minecraft:recipe_furnace` body."""

    input: Annotated[str, ItemObject] | None = None
    output: Annotated[str, ItemId] | None = None

    def set_input(self, item: str) -> None:
        """Sets the item smelted."""
        self.input = item

    def set_output(self, item: str) -> None:
        """Sets the item produced."""
        self.output = item


class _FurnaceRecipeFile(JsonObject):
    """The content of a furnace recipe file."""

    __required__: ClassVar[tuple[str, ...]] = (
        "format_version",
        "minecraft:recipe_furnace",
    )

    format_version: str = json_field(default_factory=build_version, init=False)
    recipe: _FurnaceRecipe = json_field(
        key="minecraft:recipe_furnace", default_factory=_FurnaceRecipe
    )


class SmeltingRecipe(_BaseRecipe[_FurnaceRecipeFile]):
    """A furnace recipe: an item smelted in furnaces, smokers, blast furnaces or campfires.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/recipereference/examples/recipedefinitions/recipe_furnace)
    """

    _object_type = "Smelting Recipe"

    def __init__(self, name: str, tags: Sequence[SmeltingTags]) -> None:
        """Creates a furnace recipe.

        Args:
            name (str): The name of the recipe, also its file name.
            tags (Sequence[SmeltingTags]): The stations that smelt the item.
        """
        super().__init__(name, tags)

    @staticmethod
    def _resolve_item(identifier: Item | str | Block | BlockDescriptor) -> str:
        if isinstance(identifier, (Item, Block)):
            return identifier.identifier
        if isinstance(identifier, BlockDescriptor):
            if identifier.name is None:
                raise ValueError(
                    f"BlockDescriptor without a block name cannot be used in a furnace recipe. [tags={identifier.tags}]"
                )
            return identifier.name
        if isinstance(identifier, Identifier):
            return identifier
        return str(identifier)

    def input(
        self, identifier: Item | str | Block | BlockDescriptor
    ) -> "SmeltingRecipe":
        """Sets the item smelted.

        Args:
            identifier (Item | Block | BlockDescriptor | str): The item.
        """
        self._recipe.set_input(self._resolve_item(identifier))
        return self

    def output(
        self, identifier: Item | str | Block | BlockDescriptor
    ) -> "SmeltingRecipe":
        """Sets the item produced.

        Args:
            identifier (Item | Block | BlockDescriptor | str): The item.
        """
        self._recipe.set_output(self._resolve_item(identifier))
        return self

    def queue(self) -> "SmeltingRecipe":
        return super().queue()
