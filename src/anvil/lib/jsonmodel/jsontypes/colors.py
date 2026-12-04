"""Color and time-of-day keyframe field metadata markers."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from anvil.lib.jsonmodel.types import RGB, RGB255, RGBA, RGBA255, HexRGB

from .base import NUMBER, Encoded, JsonType
from .constraints import InRange
from .objects import Wrapped

__all__ = [
    "AnyColor",
    "ColorMap",
    "Hex",
    "KeyFramed",
    "KeyFramedColor",
    "RGB255Color",
    "RGBA255Color",
    "RGBAColor",
    "RGBColor",
]

# region Constants

_BYTE = {"type": "integer", "minimum": 0, "maximum": 255}
_UNIT = {"type": "number", "minimum": 0, "maximum": 1}
_TIME = InRange(0.0, 1.0)
_COLOR_SCHEMA: dict[str, Any] = {
    "anyOf": [
        {"type": "string", "pattern": "^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$"},
        {
            "type": "array",
            "items": {"type": "number", "minimum": 0},
            "minItems": 3,
            "maxItems": 4,
        },
    ]
}

# endregion

# region Functions


def _channels(count: int, item: dict[str, Any]) -> dict[str, Any]:
    """An array of `count` color channels."""
    return {"type": "array", "items": item, "minItems": count, "maxItems": count}


def _convert_color(target: Any = None) -> Callable[[Any], Any]:
    """A function writing a color in any format as `target`, or in its own format."""

    def convert(value: Any) -> Any:
        from anvil.lib.lib import AnvilFormatter

        if target is None:
            return AnvilFormatter.convert_color(value)
        return AnvilFormatter.convert_color(value, target)

    return convert


def _frames(
    value: Any,
) -> list[tuple[float, Any]] | tuple[tuple[float, Any], ...] | None:
    """The `(time, value)` keyframes, or None when the value is a single one."""
    if isinstance(value, (list, tuple)) and (
        not value
        or all(isinstance(frame, (tuple, list)) and len(frame) == 2 for frame in value)
    ):
        return value
    return None


def _over_the_day(value: dict[str, Any]) -> dict[str, Any]:
    """The schema of a single value, or of keyframes of it keyed by time of day."""
    return {
        "anyOf": [
            value,
            {
                "type": "object",
                "propertyNames": {"pattern": "^(0(\\.[0-9]+)?|1(\\.0+)?)$"},
                "additionalProperties": value,
            },
        ]
    }


def _rgb255(value: Any) -> Any:
    from anvil.lib.lib import AnvilFormatter

    if isinstance(value, str) and len(value.removeprefix("#")) in (4, 8):
        raise ValueError(
            f"The color {value} has an alpha channel; give only the color channels."
        )
    return AnvilFormatter.convert_color(value, RGB255)


# endregion

# region Classes


@dataclass(frozen=True, slots=True)
class KeyFramed(JsonType):
    """A number, or `(time, number)` keyframes written as `{"<time>": number}` over the day.
    Each time must be from 0.0 to 1.0.

    Args:
        minimum (float, optional): The lowest value, of the number or of every keyframe.
        maximum (float, optional): The highest value, of the number or of every keyframe.
    """

    minimum: float | None = None
    maximum: float | None = None

    def validate(self, name: str, value: Any) -> None:
        frames = _frames(value)
        values = InRange(self.minimum, self.maximum)
        if frames is None:
            values.validate(name, value)
            return
        if not frames:
            raise ValueError(f"'{name}' must have at least 1 keyframe, got 0.")
        for index, (time, frame_value) in enumerate(frames):
            _TIME.validate(f"{name}[{index}] time", time)
            values.validate(f"{name}[{index}] value", frame_value)

    def encode(self, value: Any) -> Any:
        frames = _frames(value)
        if frames is None:
            return value
        return {str(time): frame_value for time, frame_value in frames}

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return _over_the_day(InRange(self.minimum, self.maximum).schema(NUMBER))


class _KeyFramedColor(JsonType):
    """A color in any format, or `(time, color)` keyframes written as `{"<time>": color}` over
    the day. Each time must be from 0.0 to 1.0. A hex color is written in full, in lower
    case."""

    def validate(self, name: str, value: Any) -> None:
        frames = _frames(value)
        if frames is None:
            return
        if not frames:
            raise ValueError(f"'{name}' must have at least 1 keyframe, got 0.")
        for index, (time, _) in enumerate(frames):
            _TIME.validate(f"{name}[{index}] time", time)

    def encode(self, value: Any) -> Any:
        from anvil.lib.lib import AnvilFormatter

        frames = _frames(value)
        if frames is None:
            return AnvilFormatter.convert_color(value)
        return {
            str(time): AnvilFormatter.convert_color(color) for time, color in frames
        }

    def schema(self, inner: dict[str, Any]) -> dict[str, Any]:
        return _over_the_day(_COLOR_SCHEMA)


# endregion

# region Markers

AnyColor = Encoded(_convert_color(), _COLOR_SCHEMA)
"""A color in any format, written in that format. A hex string is written in full, in
lower case."""

ColorMap = Wrapped("color_map")

Hex = Encoded(
    _convert_color(HexRGB), {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"}
)
"""A color in any format as a `#rrggbb` string."""

RGBColor = Encoded(_convert_color(RGB), _channels(3, _UNIT))
"""A color in any format as three numbers from 0 to 1."""

RGBAColor = Encoded(_convert_color(RGBA), _channels(4, _UNIT))
"""A color in any format as four numbers from 0 to 1."""

RGB255Color = Encoded(_rgb255, _channels(3, _BYTE))
"""A color without alpha, in any format, as three whole numbers from 0 to 255. A hex color
with an alpha channel is refused."""

RGBA255Color = Encoded(_convert_color(RGBA255), _channels(4, _BYTE))
"""A color in any format as four whole numbers from 0 to 255."""

KeyFramedColor = _KeyFramedColor()
"""A color in any format, or `(time, color)` keyframes written as `{"<time>": color}` over
the day. Each time must be from 0.0 to 1.0. A hex color is written in full, in lower case."""

# endregion
