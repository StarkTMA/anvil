"""Tests for `anvil.api.world.poi`: `PoiBlock` and `PoiTag`."""

import jsonschema
import pytest

from anvil.api.blocks.blocks import Block
from anvil.api.vanilla import MinecraftBlockTypes
from anvil.api.world.poi import PoiBlock, PoiTag
from anvil.lib.jsonmodel import Identifier
from anvil.lib.lib import AnvilIO


def _export(obj) -> dict:
    return AnvilIO._normalize_json_like(obj._document)


def test_poi_block_exports_full_payload():
    station_tag = PoiTag("work_station")
    custom_block = Block("quest_board_block")

    poi = (
        PoiBlock(
            "quest_board",
            blocks=[custom_block, MinecraftBlockTypes.Bell()],
            tickets=2,
            usable_distance=3,
            tags=[station_tag],
        )
        .add_blocks(["extra_board"])
        .add_tags(["minecraft:bee_home", "custom_tag"])
    )

    body = _export(poi)
    assert body == {
        "format_version": "1.26.40",
        "minecraft:poi_block": {
            "description": {"identifier": "test:quest_board"},
            "blocks": [
                "test:quest_board_block",
                "minecraft:bell",
                "test:extra_board",
            ],
            "tickets": 2,
            "usable_distance": 3,
            "tags": [
                "test:work_station",
                "minecraft:bee_home",
                "test:custom_tag",
            ],
        },
    }
    assert poi._path.as_posix().endswith("poi/blocks")


def test_poi_block_omits_optional_fields_when_unset():
    poi = PoiBlock("shrine", blocks=["shrine_block"])
    assert _export(poi) == {
        "format_version": "1.26.40",
        "minecraft:poi_block": {
            "description": {"identifier": "test:shrine"},
            "blocks": ["test:shrine_block"],
        },
    }


def test_poi_block_validation():
    with pytest.raises(ValueError, match="at least 1 items"):
        _export(PoiBlock("empty_poi"))

    with pytest.raises(ValueError, match="from 0 to 255"):
        _export(PoiBlock("bad_tickets", blocks=["minecraft:bell"], tickets=256))

    with pytest.raises(ValueError, match="from 0 to 255"):
        _export(PoiBlock("neg_tickets", blocks=["minecraft:bell"], tickets=-1))

    with pytest.raises(ValueError, match="from 0 to 255"):
        _export(
            PoiBlock("bad_dist", blocks=["minecraft:bell"], usable_distance=256)
        )

    with pytest.raises(ValueError, match="Invalid vanilla block"):
        _export(
            PoiBlock(
                "bad_block", blocks=[Identifier("minecraft", "not_a_real_block")]
            )
        )


def test_poi_tag_exports_hierarchy_and_omits_empty_lists():
    root = PoiTag("village_poi")
    assert _export(root) == {
        "format_version": "1.26.40",
        "minecraft:poi_tag": {
            "description": {"identifier": "test:village_poi"},
        },
    }
    assert root._path.as_posix().endswith("poi/tags")

    forge = PoiTag("forge")
    work_station = (
        PoiTag("work_station", parents=[root], children=[forge])
        .add_parents(["minecraft:acquirable_job_site"])
        .add_children(["anvil_station"])
    )
    assert _export(work_station) == {
        "format_version": "1.26.40",
        "minecraft:poi_tag": {
            "description": {"identifier": "test:work_station"},
            "children": ["test:forge", "test:anvil_station"],
            "parents": ["test:village_poi", "minecraft:acquirable_job_site"],
        },
    }


def test_poi_schemas_validate_documents():
    poi_block_schema = PoiBlock.__schema__()
    jsonschema.Draft202012Validator.check_schema(poi_block_schema)
    assert poi_block_schema["x-anvil-file"] == {
        "pack": "behavior_pack",
        "folder": "poi/blocks",
        "extension": ".json",
    }
    jsonschema.validate(
        _export(
            PoiBlock(
                "quest_board",
                blocks=["minecraft:bell"],
                tickets=1,
                usable_distance=2,
                tags=["work_station"],
            )
        ),
        poi_block_schema,
    )

    poi_tag_schema = PoiTag.__schema__()
    jsonschema.Draft202012Validator.check_schema(poi_tag_schema)
    assert poi_tag_schema["x-anvil-file"] == {
        "pack": "behavior_pack",
        "folder": "poi/tags",
        "extension": ".json",
    }
    jsonschema.validate(
        _export(PoiTag("work_station", parents=["village_poi"], children=["forge"])),
        poi_tag_schema,
    )
