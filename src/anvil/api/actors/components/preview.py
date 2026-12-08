"""Standalone entity components of Minecraft Preview releases. Everything here requires
`features.preview` in `anvilconfig.json` and is re-exported from `anvil.api.actors.components`.
"""

from dataclasses import InitVar
from typing import Annotated, Literal, Self

from anvil.api.actors.components.attributes import EntityIsCollidable
from anvil.api.actors.entity import Entity
from anvil.api.core.components import EventTrigger
from anvil.api.core.filters import Filter
from anvil.api.logic.molang import Molang
from anvil.lib.jsonmodel import (
    EntityId,
    EventName,
    InRange,
    JsonComponent,
    JsonObject,
    MinMax,
    Ordered,
    Positive,
    json_field,
    preview,
)
from anvil.lib.jsonmodel.enums import FilterSubject

__all__ = [
    "EntityCanStandOnBrittleIce",
    "EntityDealsNoCollisionDamage",
    "EntityImmovable",
    "EntityOnCollision",
    "EntityReflectProjectiles",
    "EntityRotationAlwaysFollowsHead",
    "EntitySphericalLookControl",
    "EntityTimeMarkerSensor",
    "OnCollisionTrigger",
    "TimeMarkerSensorTrigger",
]


@preview
class EntityCanStandOnBrittleIce(JsonComponent):
    """[PREVIEW] Allows an entity to stand on brittle ice.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitycomponents/minecraftcomponent_can_stand_on_brittle_ice)
    """

    identifier = "minecraft:can_stand_on_brittle_ice"


@preview
class EntityDealsNoCollisionDamage(JsonComponent):
    """[PREVIEW] Stops entities that collide into this entity from taking collision damage for
    the rest of that tick. Only `fly_into_wall` damage for now. Needs `minecraft:is_collidable`,
    and the preview entity format version.

    Args:
        filters (Filter, optional): Conditions a colliding entity must pass to take no collision damage, where `self` is this entity and `other` is the colliding entity. Without it, no colliding entity takes collision damage.
    """

    identifier = "minecraft:deals_no_collision_damage"
    _requires = (EntityIsCollidable,)

    filters: Filter | None = json_field(default=None)


@preview
class EntityImmovable(JsonComponent):
    """[PREVIEW] Makes the entity unable to move through navigation, water, knockback or
    fishing rods. Needs the 1.27.0 entity format version.
    """

    identifier = "minecraft:immovable"


@preview
class OnCollisionTrigger(JsonObject):
    """[PREVIEW] An entry of `minecraft:on_collision`: what the entity reacts to, and the event
    it runs.

    Args:
        event (str): The entity event to run.
        collides_with (Literal["entity"], optional): What the entity must collide with for the entry to react. "entity" reacts to another entity's collision box touching or overlapping the entity's, whichever of them moved. Defaults to "entity".
        filters (Filter, optional): Conditions for the event to run, where `self` is the entity and `other` is the colliding entity.
        target (FilterSubject, optional): The entity the event runs on: `FilterSubject.Self` or `FilterSubject.Other`, the colliding entity. Game default self.
        trigger_mode (Literal["once_per_contact", "continuous"], optional): When the entry is checked: only on the first tick of a contact, or every tick while it lasts. Game default "once_per_contact".
    """

    event: Annotated[str, EventName] = json_field()
    collides_with: Literal["entity"] = json_field(default="entity")
    filters: Filter | None = json_field(default=None)
    target: FilterSubject | None = json_field(default=None)
    trigger_mode: Literal["once_per_contact", "continuous"] | None = json_field(
        default=None
    )

    def __validate__(self) -> None:
        if self.target not in (None, FilterSubject.Self, FilterSubject.Other):
            raise ValueError(
                f"OnCollisionTrigger target must be self or other, got {self.target}."
            )


@preview
class EntityOnCollision(JsonComponent):
    """[PREVIEW] Runs an entity event when another entity's collision box touches or overlaps
    this entity's collision box. Detects mobs, players and falling blocks, and, when this entity
    has `minecraft:is_stackable`, other entities that have it too, such as boats and
    minecarts. Needs `minecraft:is_collidable`, and the preview entity format version.

    Args:
        triggers (list[OnCollisionTrigger]): The entries, at least one, checked in order: for each colliding entity, only the first entry whose filters pass that tick runs its event. Add them with `add_trigger`.
    """

    identifier = "minecraft:on_collision"
    _requires = (EntityIsCollidable,)

    triggers: list[OnCollisionTrigger] = json_field(default_factory=list)

    def add_trigger(
        self,
        *,
        event: str,
        collides_with: Literal["entity"] = "entity",
        filters: Filter | None = None,
        target: FilterSubject | None = None,
        trigger_mode: Literal["once_per_contact", "continuous"] | None = None,
    ) -> "EntityOnCollision":
        """Adds an entry. See `OnCollisionTrigger` for the parameters."""
        self.triggers.append(
            OnCollisionTrigger(
                event=event,
                collides_with=collides_with,
                filters=filters,
                target=target,
                trigger_mode=trigger_mode,
            )
        )
        return self

    def __validate__(self) -> None:
        if not self.triggers:
            raise ValueError("EntityOnCollision needs at least one trigger.")


@preview
class EntityReflectProjectiles(JsonComponent):
    """[PREVIEW] Allows an entity to reflect projectiles.

    Args:
        azimuth_angle (Molang | str | float, optional): Angle in degrees added to the projectile's y axis rotation. Game default 0.
        elevation_angle (Molang | str | float, optional): Angle in degrees added to the projectile's x axis rotation. Game default 0.
        reflected_projectiles (list[str | Entity], optional): Projectiles that are reflected when they hit the entity.
        reflection_scale (Molang | str | float, optional): Velocity scale of the reflected projectile. Below 1 slows it, above 1 speeds it up. Game default 1.
        reflection_sound (str, optional): Sound event played when a projectile is reflected. Game default reflect.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitycomponents/minecraftcomponent_reflect_projectiles)
    """

    identifier = "minecraft:reflect_projectiles"

    azimuth_angle: Molang | str | float | None = json_field(default=None)
    elevation_angle: Molang | str | float | None = json_field(default=None)
    reflected_projectiles: list[Annotated[str | Entity, EntityId]] | None = json_field(
        default=None
    )
    reflection_scale: Molang | str | float | None = json_field(default=None)
    reflection_sound: str | None = json_field(default=None)


@preview
class EntityRotationAlwaysFollowsHead(JsonComponent):
    """[PREVIEW] Keeps the entity's rotation aligned with its head after look behaviors run.
    This overrides the yaw set by movement components, so it is intended for entities that turn
    in place.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitycomponents/minecraftcomponent_entity_rotation_always_follows_head)
    """

    identifier = "minecraft:entity_rotation_always_follows_head"


@preview
class EntitySphericalLookControl(JsonComponent):
    """[PREVIEW] Turns the entity's head toward targets set by look behaviors along the
    shortest arc in 3D, combining upward or downward rotation (pitch) with side-to-side
    rotation (yaw) in a single turn.

    Look requests turn at the average of the pitch and yaw speeds supplied by the look behavior,
    optionally scaled by distance. With no look request, the head keeps its current direction
    unless its pitch is outside `pitch_limits`, in which case it returns toward the nearest
    limit at `pitch_recovery_speed`.

    Args:
        pitch_recovery_speed (float, optional): The speed in degrees per second used to return the head's pitch within `pitch_limits` when no look request is present, from 0 to 3600. 0 disables pitch recovery. It does not limit turning toward requested targets. Game default 60.
        reference_distance (float, optional): The distance in blocks, above 0, at or below which the look behavior's average pitch and yaw speed applies unchanged. Beyond it, the turn speed is multiplied by `reference_distance` divided by the target distance, so doubling the distance halves the speed. The distance is measured from the entity's breathing point to the requested look position, and applies only to position targets. Without it, the turn speed is not scaled by distance.
        pitch_limits (tuple[float, float], optional): The `(min, max)` pitch in degrees, each from -90 (straight up) to 90 (straight down), min not above max. Set both to the same value for a fixed pitch. Written as `{"min", "max"}`. Game default (-90, 90).

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitycomponents/minecraftcomponent_spherical_look_control)
    """

    identifier = "minecraft:spherical_look_control"

    pitch_recovery_speed: Annotated[float, InRange(0, 3600)] | None = json_field(
        default=None
    )
    reference_distance: Annotated[float, Positive] | None = json_field(default=None)
    pitch_limits: (
        Annotated[tuple[float, float], InRange(-90, 90), Ordered, MinMax] | None
    ) = json_field(default=None)


@preview
class TimeMarkerSensorTrigger(JsonObject):
    """[PREVIEW] A world clock time marker `minecraft:time_marker_sensor` listens for, and the
    event it runs.

    Args:
        clock (str): The name of the world clock to listen to.
        time_marker (str): The name of the time marker on the clock to listen for.
        event (str): Event to run when the time marker fires.
        filters (Filter, optional): Conditions for the event to run.
        target (FilterSubject, optional): The entity the event runs on. Game default self.
    """

    clock: str = json_field()
    time_marker: str = json_field()
    event: InitVar[str]
    filters: InitVar[Filter | None] = None
    target: InitVar[FilterSubject | None] = None
    on_time_marker: EventTrigger = json_field(init=False)

    def __post_init__(
        self,
        event: str,
        filters: Filter | None,
        target: FilterSubject | None,
    ) -> None:
        self.on_time_marker = EventTrigger(event=event, filters=filters, target=target)


@preview
class EntityTimeMarkerSensor(JsonComponent):
    """[PREVIEW] Runs events on this entity when named time markers fire on named world clocks.

    Args:
        triggers (list[TimeMarkerSensorTrigger]): The world clock time markers to listen for, at least one. Entries identical to an earlier one are ignored by the game. Add them with `add_trigger`.
    """

    identifier = "minecraft:time_marker_sensor"

    triggers: list[TimeMarkerSensorTrigger] = json_field(default_factory=list)

    def add_trigger(
        self,
        *,
        clock: str,
        time_marker: str,
        event: str,
        filters: Filter | None = None,
        target: FilterSubject | None = None,
    ) -> Self:
        """Adds a world clock time marker to listen for, and the event to run when it fires.

        Args:
            clock (str): The name of the world clock to listen to.
            time_marker (str): The name of the time marker on the clock to listen for.
            event (str): The event to run when the time marker fires.
            filters (Filter, optional): The conditions for the event to run.
            target (FilterSubject, optional): The entity the event runs on. Game default self.
        """
        self.triggers.append(
            TimeMarkerSensorTrigger(
                clock=clock,
                time_marker=time_marker,
                event=event,
                filters=filters,
                target=target,
            )
        )
        return self

    def __validate__(self) -> None:
        if not self.triggers:
            raise ValueError("EntityTimeMarkerSensor needs at least one trigger.")
