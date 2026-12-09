"""Tests for Bedrock filter names, schemas, and BlockDescriptor stringification."""

import pytest

from anvil.api.blocks.descriptor import BlockDescriptor
from anvil.api.core.filters import Filter
from anvil.api.items.components import ItemMaxStackSize
from anvil.api.vanilla import MinecraftBiomeTags
from anvil.lib.jsonmodel import Identifier
from anvil.lib.jsonmodel.enums import (
    DamageCause,
    FilterEquipmentDomain,
    Slots,
    Weather,
)
from anvil.lib.lib import AnvilIO


def _export(flt: Filter):
    return AnvilIO._normalize_json_like(flt)


def test_bedrock_filter_names_and_fields():
    assert _export(Filter.any_slot_empty(FilterEquipmentDomain.Hand)) == {
        "test": "any_slot_empty",
        "value": "hand",
    }
    assert _export(
        Filter.has_equipment_tag("minecraft:is_sword", FilterEquipmentDomain.Hand)
    ) == {
        "test": "has_equipment_tag",
        "domain": "hand",
        "value": "minecraft:is_sword",
    }
    assert _export(Filter.is_controlling_passenger_family("player")) == {
        "test": "is_controlling_passenger_family",
        "value": "player",
    }
    assert _export(Filter.is_game_rule("doMobSpawning")) == {
        "test": "is_game_rule",
        "domain": "doMobSpawning",
        "value": True,
    }
    assert _export(Filter.is_game_rule("keepInventory", False)) == {
        "test": "is_game_rule",
        "domain": "keepInventory",
        "value": False,
    }
    assert _export(Filter.has_damage(DamageCause.Fatal)) == {
        "test": "has_damage",
        "value": "fatal",
    }
    assert _export(Filter.has_damage("fall")) == {
        "test": "has_damage",
        "value": "fall",
    }
    assert _export(Filter.is_owner()) == {
        "test": "is_owner",
        "value": True,
    }
    assert _export(
        Filter.has_equipment("minecraft:diamond_sword", FilterEquipmentDomain.MainHand)
    ) == {
        "test": "has_equipment",
        "domain": "main_hand",
        "value": "minecraft:diamond_sword",
    }
    assert _export(Filter.has_damaged_equipment("minecraft:iron_sword")) == {
        "test": "has_damaged_equipment",
        "domain": "any",
        "value": "minecraft:iron_sword",
    }
    assert _export(
        Filter.has_same_equipment_in_slot_as(FilterEquipmentDomain.MainHand)
    ) == {
        "test": "has_same_equipment_in_slot_as",
        "domain": "main_hand",
        "value": True,
    }
    assert _export(
        Filter.has_same_equipment_in_slot_as(FilterEquipmentDomain.Body, False)
    ) == {
        "test": "has_same_equipment_in_slot_as",
        "domain": "body",
        "value": False,
    }


def test_has_same_equipment_in_slot_as_rejects_unsupported_domains():
    for invalid in (
        FilterEquipmentDomain.Any,
        FilterEquipmentDomain.Hand,
        FilterEquipmentDomain.Armor,
        FilterEquipmentDomain.Inventory,
        Slots.Mainhand,
    ):
        with pytest.raises(ValueError, match="main_hand"):
            Filter.has_same_equipment_in_slot_as(invalid)  # type: ignore[arg-type]


def test_biome_tag_group_filters_emit_direct_queries():
    assert _export(
        Filter.has_all_biome_tags([MinecraftBiomeTags.Forest, MinecraftBiomeTags.Cold])
    ) == {
        "test": "has_all_biome_tags",
        "value": ["forest", "cold"],
    }
    assert _export(
        Filter.has_any_biome_tags([MinecraftBiomeTags.Ocean, MinecraftBiomeTags.Desert])
    ) == {
        "test": "has_any_biome_tag",
        "value": ["ocean", "desert"],
    }


def test_block_weather_distance_redstone_and_item_component_filters():
    desc = BlockDescriptor(name=Identifier.parse("minecraft:stone", vanilla=True))
    assert _export(Filter.is_block(desc)) == {
        "test": "is_block",
        "value": "minecraft:stone",
    }
    assert _export(Filter.in_block(desc)) == {
        "test": "in_block",
        "value": "minecraft:stone",
    }
    assert _export(Filter.weather(Weather.Rain)) == {
        "test": "weather",
        "value": "rain",
    }
    assert _export(Filter.weather_at_position(Weather.Clear)) == {
        "test": "weather_at_position",
        "value": "clear",
    }
    assert _export(Filter.owner_distance(4.5)) == {
        "test": "owner_distance",
        "value": 4.5,
    }
    assert _export(Filter.target_distance(12.25)) == {
        "test": "target_distance",
        "value": 12.25,
    }
    assert _export(Filter.redstone_strength_at_position(20)) == {
        "test": "redstone_strength_at_position",
        "value": 15,
    }
    assert _export(Filter.redstone_strength_at_position(-3)) == {
        "test": "redstone_strength_at_position",
        "value": 0,
    }
    assert _export(Filter.has_item_with_component(ItemMaxStackSize)) == {
        "test": "has_item_with_component",
        "value": "minecraft:max_stack_size",
    }
    assert _export(Filter.has_item_with_component("minecraft:explode")) == {
        "test": "has_item_with_component",
        "value": "minecraft:explode",
    }
