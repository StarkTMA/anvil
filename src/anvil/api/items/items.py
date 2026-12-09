from typing import TYPE_CHECKING

from anvil.api.core.core import ANVIL
from anvil.lib.config import CONFIG
from anvil.lib.jsonmodel import Identifier
from anvil.lib.reports import ReportType
from anvil.lib.translator import AnvilTranslator

if TYPE_CHECKING:
    from anvil.api.items.client import ItemClient

__all__ = ["Item"]


class Item:
    _object_type = "Item"

    def __init__(self, name: str, is_vanilla: bool = False) -> None:
        """Creates an item: its server and client files share one identifier.

        Args:
            name (str): The item's name, with or without its namespace.
            is_vanilla (bool, optional): If the item is a vanilla one. Defaults to False.

        Raises:
            ValueError: When the name is not valid (see `Identifier.parse`), or a vanilla
                item is not in `MinecraftItemTypes`, or requires `features.preview`.
        """
        from anvil.api.items.server import ItemServer
        from anvil.lib.jsonmodel.jsontypes import check_vanilla_object

        self.identifier = Identifier.parse(
            name, vanilla=is_vanilla, object_type=self._object_type
        )
        check_vanilla_object("item", self.identifier)
        self.server = ItemServer(self.identifier, self.identifier.is_vanilla)
        self._client: ItemClient | None = None
        self._queued = False

    @property
    def name(self) -> str:
        """The item's name, without its namespace."""
        return self.identifier.name

    def __str__(self) -> str:
        return self.identifier

    @property
    def client(self) -> ItemClient:
        """The item client (its attachable), created the first time it is used."""
        from anvil.api.items.client import ItemClient

        if self._client is None:
            self._client = ItemClient(self.identifier, self.identifier.is_vanilla)
        return self._client

    def queue(self) -> "Item":
        """Queues the item's files to be exported."""
        if self._queued:
            return self
        self._queued = True
        self.server.queue()
        if self._client is not None:
            self._client.queue()
        ANVIL.__queue__(self)
        return self

    def __export__(self) -> None:
        from anvil.api.items.components import ItemDisplayName

        display_name = next(
            (
                component.value
                for component in self.server.components
                if isinstance(component, ItemDisplayName)
            ),
            self.identifier.display_name,
        )
        if display_name.startswith("item."):
            display_name = (
                AnvilTranslator().get_localization_value(display_name)
                or self.identifier.display_name
            )

        CONFIG.Report.add_report(
            ReportType.ITEM,
            vanilla=self.identifier.is_vanilla,
            col0=display_name,
            col1=self.identifier,
        )
