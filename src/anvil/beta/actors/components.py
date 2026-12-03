"""Entity components of Minecraft beta (preview) releases. Each needs `features.experimental`
in anvilconfig.json: a class is refused on export, a method on call.

A class that shares its name with one of `anvil.api.actors.components` extends it: it takes
every argument of the public class, and its docstring lists only what it adds.
"""

from dataclasses import dataclass
from typing import Annotated, Literal

from anvil.api.actors.components.ai_goals import (
    EntityAILookAtEntity as _EntityAILookAtEntity,
)
from anvil.api.actors.components.ai_goals import (
    EntityAILookAtPlayer as _EntityAILookAtPlayer,
)
from anvil.api.actors.components.ai_goals import (
    EntityAILookAtTarget as _EntityAILookAtTarget,
)
from anvil.api.actors.components.ai_goals import (
    EntityAILookAtTradingPlayer as _EntityAILookAtTradingPlayer,
)
from anvil.api.actors.components.ai_goals import (
    EntityAIRandomLookAround as _EntityAIRandomLookAround,
)
from anvil.api.actors.components.ai_goals import (
    EntityAIRandomLookAroundAndSit as _EntityAIRandomLookAroundAndSit,
)
from anvil.api.actors.components.ai_goals import (
    EntityAISummonEntity as _EntityAISummonEntity,
)
from anvil.api.actors.components.ai_goals import (
    EntityAITimerFlag1 as _EntityAITimerFlag1,
)
from anvil.api.actors.components.ai_goals import (
    EntityAITimerFlag2 as _EntityAITimerFlag2,
)
from anvil.api.actors.components.ai_goals import (
    EntityAITimerFlag3 as _EntityAITimerFlag3,
)
from anvil.api.actors.components.ai_goals import SummonChoice as _SummonChoice
from anvil.api.actors.components.ai_goals import SummonStep as _SummonStep
from anvil.api.actors.components.attributes import EntityIsCollidable
from anvil.api.actors.components.combat import EntityProjectile as _EntityProjectile
from anvil.api.actors.components.combat import EntityTeleport as _EntityTeleport
from anvil.api.actors.components.combat import EntityTrail as _EntityTrail
from anvil.api.actors.components.combat import (
    ProjectileImpactDamage as _ProjectileImpactDamage,
)
from anvil.api.actors.components.combat import (
    ProjectileSpawnAoeCloud,
    ProjectileSpawnChance,
)
from anvil.api.actors.entity import Entity
from anvil.api.blocks.blocks import Block
from anvil.api.blocks.descriptor import BlockDescriptor
from anvil.api.core.components import EventTrigger
from anvil.api.core.filters import Filter
from anvil.api.logic.molang import Molang
from anvil.lib.config import CONFIG
from anvil.lib.jsonmodel import (
    BlockId,
    EntityId,
    EventName,
    ExactMinMax,
    InRange,
    JsonComponent,
    JsonObject,
    Kept,
    Length,
    MinMax,
    NonNegative,
    Ordered,
    Positive,
    beta,
    json_field,
)
from anvil.lib.jsonmodel.enums import FilterSubject
from anvil.lib.translator import AnvilTranslator

__all__ = [
    "EntityAILookAtEntity",
    "EntityAILookAtPlayer",
    "EntityAILookAtTarget",
    "EntityAILookAtTradingPlayer",
    "EntityAIRandomLookAround",
    "EntityAIRandomLookAroundAndSit",
    "EntityAISummonEntity",
    "EntityAITimerFlag1",
    "EntityAITimerFlag2",
    "EntityAITimerFlag3",
    "EntityCanStandOnBrittleIce",
    "EntityDealsNoCollisionDamage",
    "EntityImmovable",
    "EntityOnCollision",
    "EntityProjectile",
    "EntityReflectProjectiles",
    "EntityRotationAlwaysFollowsHead",
    "EntitySphericalLookControl",
    "EntityTeleport",
    "EntityTimeMarkerSensor",
    "EntityTrail",
    "OnCollisionTrigger",
    "ProjectileImpactDamage",
    "ProjectileOnExpire",
    "SummonChoice",
    "SummonStep",
    "TimeMarkerSensorTrigger",
    "TrailPlacementCondition",
]


# region Extended public components


@beta
class ProjectileImpactDamage(_ProjectileImpactDamage):
    """[BETA] `ProjectileImpactDamage` with the options of Minecraft beta (preview) releases.
    Pass it to the public `EntityProjectile.set_on_hit`.

    Args:
        death_message_override (str, optional): The death message shown when the impact damage kills an entity, as plain text. It is added to the language file under `death.attack.<namespace>:<project>.<text>`, and that key is written. In the text, `%1$s` is the name of the killed entity and `%2$s` is the name of the projectile's owner, or of the projectile itself if it has no owner. Without it, the default projectile death message.
        scale_damage_with_difficulty (bool, optional): Whether impact damage dealt to players by mob-fired projectiles scales with the world difficulty. Game default true.
    """

    death_message_override: str | None = json_field(default=None)
    scale_damage_with_difficulty: bool | None = json_field(default=None)

    def __post_init__(self) -> None:
        if self.death_message_override is not None:
            self.death_message_override = AnvilTranslator().localize(
                self.death_message_override,
                prefix=f"death.attack.{CONFIG.NAMESPACE}:{CONFIG.PROJECT_NAME}",
            )


@beta
class ProjectileOnExpire(JsonObject):
    """[BETA] What happens at a projectile's position when its `lifetime` elapses, before it is
    removed. A part set to an object with no options is written as `{}`, which turns it on
    with the game's defaults.

    Args:
        spawn_aoe_cloud (ProjectileSpawnAoeCloud, optional): Spawns an area effect cloud.
        spawn_chance (ProjectileSpawnChance, optional): Spawns entities.
    """

    spawn_aoe_cloud: Annotated[ProjectileSpawnAoeCloud, Kept] | None = json_field(
        default=None
    )
    spawn_chance: ProjectileSpawnChance | None = json_field(default=None)


@beta
class EntityProjectile(_EntityProjectile):
    """[BETA] `minecraft:projectile` with the options of Minecraft beta (preview) releases.

    Args:
        lifetime (float | tuple[float, float], optional): How long in seconds the projectile exists before it expires, or a `(min, max)` range picked from at random when it spawns, from 0. Written as `{"min", "max"}`. Without it, the projectile never expires.
        on_expire (ProjectileOnExpire, optional): What happens at the projectile's position when `lifetime` elapses, before it is removed. Needs `lifetime`. Set it with `set_on_expire`.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitycomponents/minecraftcomponent_projectile)
    """

    lifetime: (
        Annotated[float | tuple[float, float], NonNegative, ExactMinMax] | None
    ) = json_field(default=None)
    on_expire: ProjectileOnExpire | None = json_field(default=None)

    def set_on_expire(
        self,
        *,
        spawn_aoe_cloud: ProjectileSpawnAoeCloud | None = None,
        spawn_chance: ProjectileSpawnChance | None = None,
    ) -> "EntityProjectile":
        """Sets what happens when the projectile expires. See `ProjectileOnExpire` for the parameters."""
        self.on_expire = ProjectileOnExpire(
            spawn_aoe_cloud=spawn_aoe_cloud, spawn_chance=spawn_chance
        )
        return self

    def __validate__(self) -> None:
        _EntityProjectile.__validate__(self)
        if self.on_expire is not None and self.lifetime is None:
            raise ValueError("EntityProjectile on_expire requires lifetime.")


@beta
class EntityTeleport(_EntityTeleport):
    """[BETA] `minecraft:teleport` with the options of Minecraft beta (preview) releases.

    Args:
        can_teleport_into_liquid (bool, optional): Whether the entity can teleport into blocks that hold a liquid, such as water. Game default false.
        on_teleport_sound (str, optional): Level sound event played after a successful teleport. An entity with no sound bound to it plays the default teleport sound; "undefined" teleports silently. Game default teleport.
        target_teleport_distance (float | tuple[float, float], optional): Distance teleported towards the target, or a `(min, max)` range, from -32 to 32. Negative values teleport away from the target. Written as `{"min", "max"}`. Game default (16, 16).
        target_teleport_offset (tuple[float, float, float], optional): Maximum random offset on each axis, in either direction, added to the teleport direction, from 0 to 32. The y offset is rounded down to whole blocks. Game default (4, 8, 4).

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitycomponents/minecraftcomponent_teleport)
    """

    can_teleport_into_liquid: bool | None = json_field(default=None)
    on_teleport_sound: str | None = json_field(default=None)
    target_teleport_distance: (
        Annotated[float | tuple[float, float], InRange(-32, 32), ExactMinMax] | None
    ) = json_field(default=None)
    target_teleport_offset: (
        Annotated[tuple[float, float, float], InRange(0, 32)] | None
    ) = json_field(default=None)


@beta
class EntityAITimerFlag1(_EntityAITimerFlag1):
    """[BETA] `minecraft:behavior.timer_flag_1` with the options of Minecraft beta (preview) releases.

    Args:
        trigger_on_end_when_interrupted (bool, optional): Whether the `on_end` events run when another goal interrupts this goal before its duration elapses. Game default true.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitygoals/minecraftbehavior_timer_flag_1)
    """

    trigger_on_end_when_interrupted: bool | None = json_field(default=None)


@beta
class EntityAITimerFlag2(_EntityAITimerFlag2):
    """[BETA] `minecraft:behavior.timer_flag_2` with the options of Minecraft beta (preview) releases.

    Args:
        trigger_on_end_when_interrupted (bool, optional): Whether the `on_end` events run when another goal interrupts this goal before its duration elapses. Game default true.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitygoals/minecraftbehavior_timer_flag_2)
    """

    trigger_on_end_when_interrupted: bool | None = json_field(default=None)


@beta
class EntityAITimerFlag3(_EntityAITimerFlag3):
    """[BETA] `minecraft:behavior.timer_flag_3` with the options of Minecraft beta (preview) releases.

    Args:
        trigger_on_end_when_interrupted (bool, optional): Whether the `on_end` events run when another goal interrupts this goal before its duration elapses. Game default true.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitygoals/minecraftbehavior_timer_flag_3)
    """

    trigger_on_end_when_interrupted: bool | None = json_field(default=None)


@dataclass(kw_only=True, eq=False)
class _LookTurnSpeed:
    """The head turn speeds that Minecraft beta (preview) releases add to the look goals.
    A plain dataclass with empty slots rather than a `JsonObject`, because two `JsonObject`
    bases cannot be mixed. List it first so its fields are written last.
    """

    __slots__ = ()

    turn_speed_horizontal: Annotated[float, InRange(0, 3600)] | None = json_field(
        default=None
    )
    turn_speed_vertical: Annotated[float, InRange(0, 3600)] | None = json_field(
        default=None
    )


@beta
class EntityAILookAtEntity(_LookTurnSpeed, _EntityAILookAtEntity):
    """[BETA] `minecraft:behavior.look_at_entity` with the options of Minecraft beta (preview) releases.

    Args:
        turn_speed_horizontal (float, optional): The maximum speed, in degrees per second, at which the mob turns its head left or right (yaw) toward the target, from 0 to 3600. Game default 200.
        turn_speed_vertical (float, optional): The maximum speed, in degrees per second, at which the mob turns its head up or down (pitch) toward the target, from 0 to 3600. Game default 800.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitygoals/minecraftbehavior_look_at_entity)
    """


@beta
class EntityAILookAtPlayer(_LookTurnSpeed, _EntityAILookAtPlayer):
    """[BETA] `minecraft:behavior.look_at_player` with the options of Minecraft beta (preview) releases.

    Args:
        turn_speed_horizontal (float, optional): The maximum speed, in degrees per second, at which the mob turns its head left or right (yaw) toward the target, from 0 to 3600. Game default 200.
        turn_speed_vertical (float, optional): The maximum speed, in degrees per second, at which the mob turns its head up or down (pitch) toward the target, from 0 to 3600. Game default 800.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitygoals/minecraftbehavior_look_at_player)
    """


@beta
class EntityAILookAtTarget(_LookTurnSpeed, _EntityAILookAtTarget):
    """[BETA] `minecraft:behavior.look_at_target` with the options of Minecraft beta (preview) releases.

    Args:
        turn_speed_horizontal (float, optional): The maximum speed, in degrees per second, at which the mob turns its head left or right (yaw) toward the target, from 0 to 3600. Game default 200.
        turn_speed_vertical (float, optional): The maximum speed, in degrees per second, at which the mob turns its head up or down (pitch) toward the target, from 0 to 3600. Game default 800.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitygoals/minecraftbehavior_look_at_target)
    """


@beta
class EntityAILookAtTradingPlayer(_LookTurnSpeed, _EntityAILookAtTradingPlayer):
    """[BETA] `minecraft:behavior.look_at_trading_player` with the options of Minecraft beta (preview) releases.

    Args:
        turn_speed_horizontal (float, optional): The maximum speed, in degrees per second, at which the mob turns its head left or right (yaw) toward the target, from 0 to 3600. Game default 200.
        turn_speed_vertical (float, optional): The maximum speed, in degrees per second, at which the mob turns its head up or down (pitch) toward the target, from 0 to 3600. Game default 800.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitygoals/minecraftbehavior_look_at_trading_player)
    """


@beta
class EntityAIRandomLookAround(_LookTurnSpeed, _EntityAIRandomLookAround):
    """[BETA] `minecraft:behavior.random_look_around` with the options of Minecraft beta (preview) releases.

    Args:
        turn_speed_horizontal (float, optional): The maximum speed, in degrees per second, at which the mob turns its head left or right (yaw) toward the target, from 0 to 3600. Game default 200.
        turn_speed_vertical (float, optional): The maximum speed, in degrees per second, at which the mob turns its head up or down (pitch) toward the target, from 0 to 3600. Game default 800.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitygoals/minecraftbehavior_random_look_around)
    """


@beta
class EntityAIRandomLookAroundAndSit(_LookTurnSpeed, _EntityAIRandomLookAroundAndSit):
    """[BETA] `minecraft:behavior.random_look_around_and_sit` with the options of Minecraft beta (preview) releases.

    Args:
        turn_speed_horizontal (float, optional): The maximum speed, in degrees per second, at which the mob turns its head left or right (yaw) toward the target, from 0 to 3600. Game default 200.
        turn_speed_vertical (float, optional): The maximum speed, in degrees per second, at which the mob turns its head up or down (pitch) toward the target, from 0 to 3600. Game default 800.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitygoals/minecraftbehavior_random_look_around_and_sit)
    """


SummonFacing = Literal[
    "default",
    "toward_self",
    "away_from_self",
    "toward_target",
    "away_from_target",
    "up",
    "down",
]
"""The direction a summoned entity faces once placed."""

_MAX_SUMMON_WEIGHT_TOTAL = 2147483647


@beta
class SummonStep(_SummonStep):
    """[BETA] `SummonStep` with the options of Minecraft beta (preview) releases. Pass it to
    the beta `SummonChoice`.

    Args:
        shape (Literal["circle", "line", "sphere"], optional): The shape the entities are summoned in. `circle` and `line` lie in the X/Z plane; `sphere` spreads them over the surface of a sphere whose radius is `size`, and needs `snap_to_ground_reach`. Game default line.
        facing (SummonFacing, optional): The direction each summoned entity faces once placed: toward or away from the center of the summoner (`toward_self`, `away_from_self`) or of the target (`toward_target`, `away_from_target`), or straight `up` or `down`. Summoned projectiles are launched in that direction. With `default`, entities keep their default rotation and projectiles are not launched. The target values need `require_target_to_start` and `require_target_to_continue` left true on the goal. Game default default.
        on_step_start (str, optional): Event run on the summoner when this step summons its first entity.
        random_offset (tuple[float, float], optional): Maximum random `(horizontal, vertical)` offset in blocks, each from 0 to 16, applied to each spawn position before ground snapping. Game default (0, 0).
        randomize_rotation (bool, optional): Gives the shape a new random orientation each time the step runs: around the vertical axis for `circle` and `line`, around each axis for `sphere`. Game default false.
        shape_y_offset (float, optional): Vertical offset in blocks applied to the shape, which otherwise starts at the position of its origin entity. Needs `snap_to_ground_reach`. Game default 0.
        snap_to_ground_reach (int, optional): Maximum number of blocks, from 0 to 64, searched from each spawn position for the ground to place the entity on: downward in the open, upward inside the ground. Nothing is summoned where no ground is found. 0 turns snapping off but still skips positions inside the ground. Without it, the search covers the heights between the summoner and its target. Required with `shape_y_offset` or the `sphere` shape.
        spawn_particle (str, optional): Particle type emitted at the center of each summoned entity. Game default none.
    """

    shape: Literal["circle", "line", "sphere"] | None = json_field(default=None)
    facing: SummonFacing | None = json_field(default=None)
    on_step_start: Annotated[str, EventName] | None = json_field(default=None)
    random_offset: Annotated[tuple[float, float], InRange(0, 16)] | None = json_field(
        default=None
    )
    randomize_rotation: bool | None = json_field(default=None)
    shape_y_offset: float | None = json_field(default=None)
    snap_to_ground_reach: Annotated[int, InRange(0, 64)] | None = json_field(
        default=None
    )
    spawn_particle: str | None = json_field(default=None)

    def __validate__(self) -> None:
        _SummonStep.__validate__(self)
        if self.snap_to_ground_reach is None and (
            self.shape == "sphere" or self.shape_y_offset is not None
        ):
            raise ValueError(
                "SummonStep needs snap_to_ground_reach with the sphere shape or "
                "shape_y_offset."
            )


@beta
class SummonChoice(_SummonChoice):
    """[BETA] `SummonChoice` with the options of Minecraft beta (preview) releases. Pass it to
    the beta `EntityAISummonEntity`.

    Args:
        weight (int, optional): Weight of this spell when one is picked at random among the eligible ones, a whole number from 1 to 10000000. Its chance is its weight divided by the total weight of the eligible spells. The weights of all spells of the goal must add up to at most 2147483647. Game default 1.
    """

    weight: Annotated[int, InRange(1, 10000000)] | None = json_field(default=None)

    def add_step(
        self,
        *,
        entity_type: str | Entity,
        base_delay: float | None = None,
        delay_per_summon: float | None = None,
        entity_lifespan: float | None = None,
        num_entities_spawned: int | None = None,
        shape: Literal["circle", "line", "sphere"] | None = None,
        size: float | None = None,
        sound_event: str | None = None,
        summon_cap: int | None = None,
        summon_cap_radius: float | None = None,
        summon_event: str | None = None,
        target: FilterSubject | None = None,
        facing: SummonFacing | None = None,
        on_step_start: str | None = None,
        random_offset: tuple[float, float] | None = None,
        randomize_rotation: bool | None = None,
        shape_y_offset: float | None = None,
        snap_to_ground_reach: int | None = None,
        spawn_particle: str | None = None,
    ) -> "SummonChoice":
        """Adds a step. See the beta `SummonStep` for the parameters."""
        self.sequence.append(
            SummonStep(
                entity_type=entity_type,
                base_delay=base_delay,
                delay_per_summon=delay_per_summon,
                entity_lifespan=entity_lifespan,
                num_entities_spawned=num_entities_spawned,
                shape=shape,
                size=size,
                sound_event=sound_event,
                summon_cap=summon_cap,
                summon_cap_radius=summon_cap_radius,
                summon_event=summon_event,
                target=target,
                facing=facing,
                on_step_start=on_step_start,
                random_offset=random_offset,
                randomize_rotation=randomize_rotation,
                shape_y_offset=shape_y_offset,
                snap_to_ground_reach=snap_to_ground_reach,
                spawn_particle=spawn_particle,
            )
        )
        return self


@beta
class EntityAISummonEntity(_EntityAISummonEntity):
    """[BETA] `minecraft:behavior.summon_entity` with the options of Minecraft beta (preview) releases.

    Args:
        look_at_target (bool, optional): Whether the goal controls where the mob looks while summoning at a target. Turn it off to let another goal running at the same time control the look direction. Game default true.
        require_target_to_continue (bool, optional): Whether a summon that has started stops when the target is lost. When false, it continues using the target position captured when it started. Game default true.
        require_target_to_start (bool, optional): Whether a summon needs a target to start. When false, it can start without one, using the mob's position and facing direction in place of the target's, and `min_activation_range` and `max_activation_range` are ignored. A target found during that summon is ignored until the next one. Game default true.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitygoals/minecraftbehavior_summon_entity)
    """

    look_at_target: bool | None = json_field(default=None)
    require_target_to_continue: bool | None = json_field(default=None)
    require_target_to_start: bool | None = json_field(default=None)

    def add_summon_choice(
        self,
        *,
        cast_duration: float | None = None,
        cooldown_time: float | None = None,
        do_casting: bool | None = None,
        filters: Filter | None = None,
        max_activation_range: float | None = None,
        min_activation_range: float | None = None,
        particle_color: str | tuple[int, int, int, int] | None = None,
        sequence: list[_SummonStep] | None = None,
        start_sound_event: str | None = None,
        weight: int | None = None,
    ) -> "EntityAISummonEntity":
        """Adds a spell. See the beta `SummonChoice` for the parameters."""
        self.summon_choices.append(
            SummonChoice(
                cast_duration=cast_duration,
                cooldown_time=cooldown_time,
                do_casting=do_casting,
                filters=filters,
                max_activation_range=max_activation_range,
                min_activation_range=min_activation_range,
                particle_color=particle_color,
                sequence=list(sequence or []),
                start_sound_event=start_sound_event,
                weight=weight,
            )
        )
        return self

    def __validate__(self) -> None:
        _EntityAISummonEntity.__validate__(self)
        total = sum(
            1 if choice.weight is None else choice.weight
            for choice in self.summon_choices
        )
        if total > _MAX_SUMMON_WEIGHT_TOTAL:
            raise ValueError(
                f"EntityAISummonEntity weights add up to {total}, above "
                f"{_MAX_SUMMON_WEIGHT_TOTAL}."
            )
        if self.require_target_to_start is False or (
            self.require_target_to_continue is False
        ):
            for choice in self.summon_choices:
                for step in choice.sequence:
                    facing = getattr(step, "facing", None)
                    if facing in ("toward_target", "away_from_target"):
                        raise ValueError(
                            f"SummonStep facing {facing!r} needs require_target_to_start "
                            "and require_target_to_continue left true."
                        )


# endregion

# region New components


@beta
class EntityCanStandOnBrittleIce(JsonComponent):
    """[BETA] Allows an entity to stand on brittle ice.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitycomponents/minecraftcomponent_can_stand_on_brittle_ice)
    """

    identifier = "minecraft:can_stand_on_brittle_ice"


@beta
class EntityDealsNoCollisionDamage(JsonComponent):
    """[BETA] Stops entities that collide into this entity from taking collision damage for the
    rest of that tick. Only `fly_into_wall` damage for now. Needs `minecraft:is_collidable`,
    and the beta entity format version.

    Args:
        filters (Filter, optional): Conditions a colliding entity must pass to take no collision damage, where `self` is this entity and `other` is the colliding entity. Without it, no colliding entity takes collision damage.
    """

    identifier = "minecraft:deals_no_collision_damage"
    _requires = (EntityIsCollidable,)

    filters: Filter | None = json_field(default=None)


@beta
class EntityImmovable(JsonComponent):
    """[BETA] Makes the entity unable to move through navigation, water, knockback or fishing
    rods. Needs the 1.27.0 entity format version.
    """

    identifier = "minecraft:immovable"


@beta
class OnCollisionTrigger(JsonObject):
    """[BETA] An entry of `minecraft:on_collision`: what the entity reacts to, and the event it
    runs.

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


@beta
class EntityOnCollision(JsonComponent):
    """[BETA] Runs an entity event when another entity's collision box touches or overlaps this
    entity's collision box. Detects mobs, players and falling blocks, and, when this entity
    has `minecraft:is_stackable`, other entities that have it too, such as boats and
    minecarts. Needs `minecraft:is_collidable`, and the beta entity format version.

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


@beta
class EntityReflectProjectiles(JsonComponent):
    """[BETA] Allows an entity to reflect projectiles.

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


@beta
class EntityRotationAlwaysFollowsHead(JsonComponent):
    """[BETA] Keeps the entity's rotation aligned with its head after look behaviors run. This overrides the yaw set by movement components, so it is intended for entities that turn in place.

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitycomponents/minecraftcomponent_entity_rotation_always_follows_head)
    """

    identifier = "minecraft:entity_rotation_always_follows_head"


@beta
class EntitySphericalLookControl(JsonComponent):
    """[BETA] Turns the entity's head toward targets set by look behaviors along the shortest arc in 3D,
    combining upward or downward rotation (pitch) with side-to-side rotation (yaw) in a single turn.

    Look requests turn at the average of the pitch and yaw speeds supplied by the look behavior,
    optionally scaled by distance. With no look request, the head keeps its current direction unless
    its pitch is outside `pitch_limits`, in which case it returns toward the nearest limit at
    `pitch_recovery_speed`.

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


@beta
class TimeMarkerSensorTrigger(JsonObject):
    """[BETA] A world clock time marker `minecraft:time_marker_sensor` listens for, and the event it runs.

    Args:
        clock (str): The name of the world clock to listen to.
        time_marker (str): The name of the time marker on the clock to listen for.
        on_time_marker (EventTrigger): Event to run when the time marker fires, with its conditions and target.
    """

    clock: str = json_field()
    time_marker: str = json_field()
    on_time_marker: EventTrigger = json_field()


@beta
class EntityTimeMarkerSensor(JsonComponent):
    """[BETA] Runs events on this entity when named time markers fire on named world clocks.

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
    ) -> "EntityTimeMarkerSensor":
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
                on_time_marker=EventTrigger(
                    event=event, filters=filters, target=target
                ),
            )
        )
        return self

    def __validate__(self) -> None:
        if not self.triggers:
            raise ValueError("EntityTimeMarkerSensor needs at least one trigger.")


@beta
class TrailPlacementCondition(JsonObject):
    """[BETA] A block requirement of `minecraft:trail`, checked at a vertical offset from each
    placement position. All conditions must pass; the block types of one condition are
    alternatives.

    Args:
        block_types (list[str | Block | BlockDescriptor]): Blocks that satisfy the condition, at least one.
        y_offset (int, optional): Vertical offset from the placement position, from -16 to 16. Game default 0.
    """

    block_types: Annotated[
        list[Annotated[str | Block | BlockDescriptor, BlockId]], Length(1)
    ] = json_field()
    y_offset: Annotated[int, InRange(-16, 16)] | None = json_field(default=None)


@beta
class EntityTrail(JsonComponent):
    """[BETA] Makes the entity leave a trail of blocks as it moves, in the form of Minecraft beta
    (preview) releases. Obeys Mob Griefing rules. It writes `minecraft:trail` like the public
    `EntityTrail`, which keeps the older options, and clashes with it: an entity cannot use both.

    Args:
        block_type (str | Block | BlockDescriptor, optional): The block placed. A solid block cannot be placed at the entity's position when `offset` is (0, 0, 0). Game default air.
        extent (int, optional): Maximum horizontal distance from the center at which blocks are placed, from 0 to 16. Game default 0.
        offset (tuple[float, float, float], optional): Offset from the entity where blocks are placed and checked, capped at 16 blocks. X and Z follow the entity's nearest cardinal facing; Y is vertical. Game default (0, 0, 0).
        place_only_on_block_position_change (bool, optional): Places blocks only on ticks where the bottom of the entity moves into another block position, or where it lands. Game default false.
        placement_checks (Literal["none", "block", "standard"], optional): The checks at each placement position: "none" skips them, "block" applies the block placement conditions, "standard" applies the standard block placement rules, including clearance from entities in the way. Game default "block".
        placement_conditions (list[TrailPlacementCondition], optional): Block requirements around each placement position, at least one. Add them with `add_placement_condition`. Game default one condition, air at y offset 0.
        placement_filter (Filter, optional): Conditions on the entity for blocks to be placed.
        shape (Literal["corners", "square", "circle"], optional): The horizontal placement pattern: four corner blocks, a filled square or a filled disk. Game default "corners".

    ## [Documentation reference](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/entityreference/examples/entitycomponents/minecraftcomponent_trail)
    """

    identifier = "minecraft:trail"
    _clashes = (_EntityTrail,)

    block_type: Annotated[str | Block | BlockDescriptor, BlockId] | None = json_field(
        default=None
    )
    extent: Annotated[int, InRange(0, 16)] | None = json_field(default=None)
    offset: tuple[float, float, float] | None = json_field(default=None)
    place_only_on_block_position_change: bool | None = json_field(default=None)
    placement_checks: Literal["none", "block", "standard"] | None = json_field(
        default=None
    )
    placement_conditions: Annotated[list[TrailPlacementCondition], Length(1)] | None = (
        json_field(default=None)
    )
    placement_filter: Filter | None = json_field(default=None)
    shape: Literal["corners", "square", "circle"] | None = json_field(default=None)

    def add_placement_condition(
        self,
        *,
        block_types: list[str | Block | BlockDescriptor],
        y_offset: int | None = None,
    ) -> "EntityTrail":
        """Adds a block requirement checked at a vertical offset from each placement position.

        Args:
            block_types (list[str | Block | BlockDescriptor]): Blocks that satisfy the condition, at least one. Any of them passes.
            y_offset (int, optional): Vertical offset from the placement position, from -16 to 16. Game default 0.
        """
        if self.placement_conditions is None:
            self.placement_conditions = []
        self.placement_conditions.append(
            TrailPlacementCondition(block_types=block_types, y_offset=y_offset)
        )
        return self


# endregion
