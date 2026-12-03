"""Core `JsonType` primitives, schema helpers, and identifier markers."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from typing import Any, Literal

NUMBER: dict[str, Any] = {"type": "number"}
STRING: dict[str, Any] = {"type": "string"}


def _object_schema(
    properties: dict[str, dict[str, Any]], optional: tuple[str, ...] = ()
) -> dict[str, Any]:
    """An object with exactly these keys, all required but the `optional` ones."""
    return {
        "type": "object",
        "properties": properties,
        "required": [key for key in properties if key not in optional],
        "additionalProperties": False,
    }


class KeptObject(dict):
    """A JSON object written even when it is empty. Anvil drops empty objects on export, but
    some keys are switches whose empty object turns a behavior on (`"remove_on_hit": {}`).
    """


class JsonType:
    """Metadata in `Annotated` that checks, encodes and describes a field's value.

    The annotation's own type is checked first; a JsonType adds what the type cannot say.
    Several stack and apply in order: `Annotated[float, MetersPerSecond(4), RangeMinMax]`
    converts the speed, then writes the pair as `range_min`/`range_max`.

    `encode` gets the Python value and returns its JSON form; parts and tuples in what it
    returns are written as usual. A JsonType that leaves `encode` alone lets the inner type
    write the value, metadata nested inside it included.
    """

    def validate(self, name: str, value: Any) -> None:
        """Checks beyond the type.

        Args:
            name (str): The field name, for the error message.
            value (Any): The value, already checked against the annotation's type.

        Raises:
            ValueError: The value breaks the rule.
        """

    def encode(self, value: Any) -> Any:
        """The JSON form of the value.

        Args:
            value (Any): The value, already validated.
        """
        return value

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        """The schema of the written value.

        Args:
            inner (dict[str, Any]): The schema of the annotation's type, or of the metadata
                before.
        """
        return inner

    def decode(self, data: Any) -> Any:
        """The value `encode` was given, from its parsed JSON form.

        Args:
            data (Any): The parsed JSON.

        Raises:
            TypeError: The metadata writes the value in another form and cannot read it back.
        """
        if type(self).encode is not JsonType.encode:
            raise TypeError(f"{type(self).__name__} cannot be read back from JSON.")
        return data


@dataclass(frozen=True, slots=True)
class Encoded(JsonType):
    """Writes the value through a function.

    Args:
        function (Callable[[Any], Any]): Turns the value into its JSON form.
        written (JsonSchema | Callable[[JsonSchema], JsonSchema], optional): The schema of
            what the function writes, or a function of the annotation type's schema. None
            keeps the annotation type's schema.
    """

    function: Callable[[Any], Any]
    written: dict[str, Any] | Callable[[dict[str, Any]], dict[str, Any]] | None = None

    def encode(self, value: Any) -> Any:
        return self.function(value)

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        if callable(self.written):
            return self.written(inner)
        return inner if self.written is None else self.written


@dataclass(frozen=True, slots=True)
class _Checked(JsonType):
    """Checks the value with `check`, then writes and reads it with `write`, so one ready-made
    marker does both."""

    check: JsonType
    write: JsonType

    def validate(self, name: str, value: Any) -> None:
        self.check.validate(name, value)
        self.write.validate(name, value)

    def encode(self, value: Any) -> Any:
        return self.write.encode(value)

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return self.write.schema(self.check.schema(inner))

    def decode(self, data: Any) -> Any:
        return self.write.decode(data)


@cache
def _vanilla_ids(kind: str, experimental: bool) -> frozenset[str]:
    """The vanilla ids of a kind, with the experimental ones when `experimental`."""
    if kind == "item":
        from anvil.api.vanilla import vanilla_items_ids
        from anvil.beta.vanilla import beta_vanilla_items_ids as beta_items_ids

        return frozenset(
            [*vanilla_items_ids(), *(beta_items_ids() if experimental else ())]
        )
    if kind == "block":
        from anvil.api.vanilla import vanilla_block_ids
        from anvil.beta.vanilla import beta_vanilla_block_ids as beta_block_ids

        return frozenset(
            [*vanilla_block_ids(), *(beta_block_ids() if experimental else ())]
        )
    from anvil.api.vanilla import vanilla_entities_ids
    from anvil.beta.vanilla import beta_vanilla_entities_ids as beta_entities_ids

    return frozenset(
        [*vanilla_entities_ids(), *(beta_entities_ids() if experimental else ())]
    )


def check_vanilla_object(
    kind: Literal["item", "block", "entity"], identifier: Any, field: str = ""
) -> None:
    """Refuses a vanilla identifier that names no vanilla object of its kind, or one of
    Minecraft beta (preview) releases without `features.experimental`. Other identifiers pass.

    Args:
        kind (Literal["item", "block", "entity"]): What the identifier names.
        identifier (Identifier): The identifier checked.
        field (str, optional): The field it was given to, for the error message.

    Raises:
        BetaError: When the object is a beta one and `features.experimental` is off.
        ValueError: When it is not a vanilla object of that kind.
    """
    from anvil.lib.config import CONFIG, BetaError

    if not identifier.is_vanilla:
        return
    vanilla_id = f"{identifier.namespace}:{identifier.name}"
    if vanilla_id in _vanilla_ids(kind, CONFIG._EXPERIMENTAL):
        return
    label = kind.capitalize()
    where = f" Field [{field}]" if field else ""
    if vanilla_id in _vanilla_ids(kind, True):
        raise BetaError(
            f"Vanilla {kind} '{identifier}' is experimental: turn on "
            f"features.experimental in anvilconfig.json. {label} [{identifier}]{where}"
        )
    types = "MinecraftEntityTypes" if kind == "entity" else f"Minecraft{label}Types"
    raise ValueError(
        f"Invalid vanilla {kind} '{identifier}'. Please use a valid vanilla "
        f"{kind} from {types}. {label} [{identifier}]{where}"
    )


@dataclass(frozen=True, slots=True)
class VanillaId(JsonType):
    """A reference to an item, block or entity. A vanilla `Identifier`, such as one from
    `MinecraftItemTypes`, must name a vanilla object of that kind, and so must the name of a
    `BlockDescriptor`. An `Item`, `Block` or `Entity` checked itself when it was created, and
    a plain string is written as given.

    Args:
        kind (Literal["item", "block", "entity"]): What the reference names.
    """

    kind: Literal["item", "block", "entity"]

    def validate(self, name: str, value: Any) -> None:
        from anvil.api.blocks.descriptor import BlockDescriptor

        from ..identifier import Identifier

        if isinstance(value, BlockDescriptor):
            value = value.name
        if isinstance(value, Identifier):
            check_vanilla_object(self.kind, value, name)


AsIdentifier = Encoded(lambda value: getattr(value, "identifier", value), STRING)
"""Anything with an `identifier`, such as a `JsonFile`, an `Entity` or an `Item`, as that
identifier; any other value, such as a plain string, as given."""


def _in_project(value: str) -> str:
    from anvil.lib.config import CONFIG

    return value if ":" in value else f"{CONFIG.NAMESPACE}:{value}"


PropertyName = Encoded(_in_project)
"""A name in the project namespace when it has none: `"size"` is `"<namespace>:size"`."""


@dataclass(frozen=True, slots=True)
class IndexInto(JsonType):
    """A position in `names` as the name at that position.

    Args:
        names (tuple[str, ...]): The names, in order.
    """

    names: tuple[str, ...]

    def encode(self, value: Any) -> Any:
        return self.names[value]

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return {"enum": list(self.names)}
