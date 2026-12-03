"""Entity filters of Minecraft beta (preview) releases. Each beta test needs
`features.experimental` in anvilconfig.json and is refused when called."""

from anvil.api.core.filters import Filter as _Filter
from anvil.lib.jsonmodel import beta
from anvil.lib.jsonmodel.enums import FilterOperation, FilterSubject

__all__ = ["Filter"]


class Filter(_Filter):
    """[BETA] `Filter` with the tests of Minecraft beta (preview) releases. Has every public
    `Filter` test too."""

    @classmethod
    @beta
    def speed(
        cls,
        value: float,
        *,
        subject: FilterSubject = FilterSubject.Self,
        operator: FilterOperation = FilterOperation.Equals,
    ) -> "Filter":
        """[BETA] Tests the subject entity's speed in meters per second.

        Args:
            value (float): Speed in meters per second.
            subject (FilterSubject, optional): Subject to test. Defaults to FilterSubject.Self.
            operator (FilterOperation, optional): Operation to use. Defaults to FilterOperation.Equals.

        Example:
            Filter.speed(4.0, operator=FilterOperation.Greater)
        """
        return cls("speed", subject, operator, None, value)

    @classmethod
    @beta
    def horizontal_speed(
        cls,
        value: float,
        *,
        subject: FilterSubject = FilterSubject.Self,
        operator: FilterOperation = FilterOperation.Equals,
    ) -> "Filter":
        """[BETA] Tests the subject entity's horizontal speed in meters per second.

        Args:
            value (float): Horizontal speed in meters per second.
            subject (FilterSubject, optional): Subject to test. Defaults to FilterSubject.Self.
            operator (FilterOperation, optional): Operation to use. Defaults to FilterOperation.Equals.

        Example:
            Filter.horizontal_speed(0.0)
        """
        return cls("horizontal_speed", subject, operator, None, value)

    @classmethod
    @beta
    def vertical_speed(
        cls,
        value: float,
        *,
        subject: FilterSubject = FilterSubject.Self,
        operator: FilterOperation = FilterOperation.Equals,
    ) -> "Filter":
        """[BETA] Tests the subject entity's signed vertical speed in meters per second. Positive moves up, negative moves down.

        Args:
            value (float): Signed vertical speed in meters per second.
            subject (FilterSubject, optional): Subject to test. Defaults to FilterSubject.Self.
            operator (FilterOperation, optional): Operation to use. Defaults to FilterOperation.Equals.

        Example:
            Filter.vertical_speed(0.0, operator=FilterOperation.Less)
        """
        return cls("vertical_speed", subject, operator, None, value)

    @classmethod
    @beta
    def is_owned_by_self(
        cls,
        value: bool = True,
        *,
        subject: FilterSubject = FilterSubject.Other,
        operator: FilterOperation = FilterOperation.Equals,
    ) -> "Filter":
        """[BETA] Tests whether the subject entity is owned by the calling entity.

        Args:
            value (bool, optional): Whether the subject is owned by the calling entity. Defaults to True.
            subject (FilterSubject, optional): Subject to test. Defaults to FilterSubject.Other.
            operator (FilterOperation, optional): Operation to use. Defaults to FilterOperation.Equals.

        Example:
            Filter.is_owned_by_self(subject=FilterSubject.Target)
        """
        return cls("is_owned_by_self", subject, operator, None, value)
