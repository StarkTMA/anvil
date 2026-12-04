"""Builds `anvil.api.vanilla` from scratch out of the vanilla metadata in Mojang's
bedrock-samples repository, at a release tag chosen by hand, and optionally a preview tag
for the content of Minecraft Preview releases.

```
python tools/update_vanilla.py v1.26.60.5
python tools/update_vanilla.py v1.26.60.5 v1.27.0.20-preview
```

`anvil.api.vanilla` is deleted and rewritten on every run. Mojang's metadata has no tags or
potion types, so those lists are kept by hand below.

Preview content (what the preview has and the release lacks, plus `EXPERIMENTAL_IN_RELEASE`)
is merged directly into `anvil.api.vanilla` behind `features.preview` checks (`PreviewStrEnum`
+ `preview_member(...)` for enums, `preview_vanilla_*_ids()` + factory checks for factories,
and `[PREVIEW]` docstrings in `.pyi` stubs).

Releases: https://github.com/Mojang/bedrock-samples/tags
"""

import json
import re
import shutil
import sys
from pathlib import Path
from urllib.request import urlopen

METADATA_URL = "https://raw.githubusercontent.com/Mojang/bedrock-samples/{tag}/metadata/vanilladata_modules/mojang-{name}.json"
ATLAS_URL = "https://raw.githubusercontent.com/Mojang/bedrock-samples/{tag}/resource_pack/textures/{name}.json"
SRC = Path(__file__).resolve().parent.parent / "src" / "anvil"
VANILLA = SRC / "api" / "vanilla"

# Experimental content that the release metadata lists although the release needs the
# experimental toggle for it. Mojang's metadata doesn't mark it, so it is kept by hand.
EXPERIMENTAL_IN_RELEASE = {
    "minecraft:disc_press",
    "minecraft:frostbite",
    "minecraft:frostbite_spawn_egg",
    "minecraft:freezing",
    "minecraft:ice_ball",
    "minecraft:ice_caves",
    "minecraft:ice_crystal",
    "minecraft:icicle",
}

ITEM_TAGS = [
    "minecraft:arrow",
    "minecraft:banner",
    "minecraft:boat",
    "minecraft:boats",
    "minecraft:bookshelf_books",
    "minecraft:chainmail_tier",
    "minecraft:coals",
    "minecraft:copper_tier",
    "minecraft:crimson_stems",
    "minecraft:decorated_pot_sherds",
    "minecraft:diamond_tier",
    "minecraft:digger",
    "minecraft:door",
    "minecraft:golden_tier",
    "minecraft:hanging_actor",
    "minecraft:hanging_sign",
    "minecraft:horse_armor",
    "minecraft:iron_tier",
    "minecraft:is_armor",
    "minecraft:is_axe",
    "minecraft:is_cooked",
    "minecraft:is_fish",
    "minecraft:is_food",
    "minecraft:is_hoe",
    "minecraft:is_meat",
    "minecraft:is_minecart",
    "minecraft:is_pickaxe",
    "minecraft:is_shovel",
    "minecraft:is_sword",
    "minecraft:is_tool",
    "minecraft:is_trident",
    "minecraft:leather_tier",
    "minecraft:lectern_books",
    "minecraft:leaves",
    "minecraft:logs",
    "minecraft:logs_that_burn",
    "minecraft:mangrove_logs",
    "minecraft:music_disc",
    "minecraft:netherite_tier",
    "minecraft:planks",
    "minecraft:sand",
    "minecraft:sign",
    "minecraft:soul_fire_base_blocks",
    "minecraft:spawn_egg",
    "minecraft:stone_bricks",
    "minecraft:stone_crafting_materials",
    "minecraft:stone_tier",
    "minecraft:stone_tool_materials",
    "minecraft:transform_materials",
    "minecraft:transform_templates",
    "minecraft:transformable_items",
    "minecraft:trim_templates",
    "minecraft:trimmable_armors",
    "minecraft:vibration_damper",
    "minecraft:warped_stems",
    "minecraft:wooden_slabs",
    "minecraft:wooden_tier",
    "minecraft:wool",
    "minecraft:egg",
    "minecraft:chest_boat",
    "minecraft:harness",
    "minecraft:is_shears",
    "minecraft:is_spear",
    "minecraft:metal_nuggets",
    "minecraft:nautilus_armor",
    "minecraft:piglin_loved",
    "minecraft:piglin_repellents",
    "minecraft:trim_materials",
    "minecraft:sulfur_cube_archetype_explosive",
    "minecraft:sulfur_cube_archetype_bouncy",
    "minecraft:sulfur_cube_archetype_regular",
    "minecraft:sulfur_cube_archetype_slow_flat",
    "minecraft:sulfur_cube_archetype_fast_flat",
    "minecraft:sulfur_cube_archetype_light",
    "minecraft:sulfur_cube_archetype_fast_sliding",
    "minecraft:sulfur_cube_archetype_slow_sliding",
    "minecraft:sulfur_cube_archetype_sticky",
    "minecraft:sulfur_cube_archetype_high_resistance",
]

PREVIEW_ITEM_TAGS = [
    "minecraft:sulfur_cube_archetype_slow_bouncy",
    "minecraft:sulfur_cube_archetype_hot",
    "minecraft:sulfur_cube_archetype_cold",
]

BLOCK_TAGS = [
    "wood",
    "log",
    "oak",
    "spruce",
    "birch",
    "jungle",
    "acacia",
    "dark_oak",
    "trapdoors",
    "one_way_collidable",
    "pumpkin",
    "plant",
    "stone",
    "metal",
    "diamond_pick_diggable",
    "gold_pick_diggable",
    "iron_pick_diggable",
    "stone_pick_diggable",
    "wood_pick_diggable",
    "dirt",
    "sand",
    "gravel",
    "grass",
    "snow",
    "rail",
    "water",
    "mob_spawner",
    "lush_plants_replaceable",
    "azalea_log_replaceable",
    "not_feature_replaceable",
    "text_sign",
    "minecraft:crop",
    "fertilize_area",
    "minecraft:leaves",
    "minecraft:cornerable_stairs",
    "minecraft:has_fence_connections",
    "minecraft:diamond_tier_destructible",
    "minecraft:iron_tier_destructible",
    "minecraft:is_axe_item_destructible",
    "minecraft:is_hatchet_item_destructible",
    "minecraft:is_item_tier_destructible",
    "minecraft:is_hoe_item_destructible",
    "minecraft:is_mace_item_destructible",
    "minecraft:is_pickaxe_item_destructible",
    "minecraft:is_shears_item_destructible",
    "minecraft:is_shovel_item_destructible",
    "minecraft:is_sword_item_destructible",
    "minecraft:netherite_tier_destructible",
    "minecraft:stone_tier_destructible",
]

BIOME_TAGS = [
    "animal",
    "basalt_deltas",
    "beach",
    "bee_habitat",
    "birch",
    "caves",
    "cherry_grove",
    "cold",
    "crimson_forest",
    "dark_oak",
    "deep",
    "deep_dark",
    "desert",
    "dripstone_caves",
    "edge",
    "extreme_hills",
    "fast_fishing",
    "flower_forest",
    "forest",
    "frozen",
    "frozen_peaks",
    "grove",
    "high_seas",
    "hills",
    "ice",
    "ice_plains",
    "jagged_peaks",
    "jungle",
    "lakes",
    "lukewarm",
    "lush_caves",
    "mangrove_swamp",
    "mega",
    "mesa",
    "monster",
    "mooshroom_island",
    "mountain",
    "mutated",
    "nether",
    "nether_wastes",
    "netherwart_forest",
    "no_legacy_worldgen",
    "ocean",
    "overworld",
    "overworld_generation",
    "plains",
    "plateau",
    "rare",
    "river",
    "roofed",
    "savanna",
    "shore",
    "slime",
    "snowy_slopes",
    "soulsand_valley",
    "spawn_endermen",
    "spawn_few_piglins",
    "spawn_few_zombified_piglins",
    "spawn_ghast",
    "spawn_magma_cubes",
    "spawn_many_magma_cubes",
    "spawn_piglin",
    "spawn_zombified_piglin",
    "stone",
    "surface_mineshaft",
    "swamp",
    "swamp_water_huge_mushroom",
    "taiga",
    "the_end",
    "warm",
    "warped_forest",
]

POTION_EFFECT_TYPES = [
    "minecraft:awkward",
    "minecraft:fire_resistance",
    "minecraft:harming",
    "minecraft:healing",
    "minecraft:infested",
    "minecraft:invisibility",
    "minecraft:leaping",
    "minecraft:long_fire_resistance",
    "minecraft:long_invisibility",
    "minecraft:long_leaping",
    "minecraft:long_mundane",
    "minecraft:long_nightvision",
    "minecraft:long_poison",
    "minecraft:long_regeneration",
    "minecraft:long_slow_falling",
    "minecraft:long_slowness",
    "minecraft:long_strength",
    "minecraft:long_swiftness",
    "minecraft:long_turtle_master",
    "minecraft:long_water_breathing",
    "minecraft:long_weakness",
    "minecraft:mundane",
    "minecraft:nightvision",
    "minecraft:oozing",
    "minecraft:poison",
    "minecraft:regeneration",
    "minecraft:slow_falling",
    "minecraft:slowness",
    "minecraft:strength",
    "minecraft:strong_harming",
    "minecraft:strong_healing",
    "minecraft:strong_leaping",
    "minecraft:strong_poison",
    "minecraft:strong_regeneration",
    "minecraft:strong_slowness",
    "minecraft:strong_strength",
    "minecraft:strong_swiftness",
    "minecraft:strong_turtle_master",
    "minecraft:swiftness",
    "minecraft:thick",
    "minecraft:turtle_master",
    "minecraft:water",
    "minecraft:water_breathing",
    "minecraft:weakness",
    "minecraft:weaving",
    "minecraft:wind_charged",
    "minecraft:wither",
]

POTION_LIQUID_TYPES = ["Consume", "ThrownLingering", "ThrownSplash"]

POTION_TYPES = [
    "water",
    "awkward",
    "mundane",
    "thick",
    "healing",
    "regeneration",
    "swiftness",
    "strength",
    "harming",
    "poison",
    "slowness",
    "weakness",
    "water_breathing",
    "fire_resistance",
    "nightvision",
    "invisibility",
    "leaping",
    "slow_falling",
    "turtle_master",
    "wither",
    "strong_healing",
    "strong_harming",
    "long_leaping",
    "strong_leaping",
    "long_nightvision",
    "long_poison",
    "strong_poison",
    "long_regeneration",
    "strong_regeneration",
    "long_slowness",
    "strong_slowness",
    "long_strength",
    "strong_strength",
    "long_swiftness",
    "strong_swiftness",
    "long_turtle_master",
    "strong_turtle_master",
    "long_water_breathing",
    "long_fire_resistance",
    "long_invisibility",
    "long_slow_falling",
    "long_weakness",
    "strong_wither",
]

SNAKE = """def _to_snake(s: str) -> str:
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\\1_\\2", s)
    s = re.sub(r"([a-z\\d])([A-Z])", r"\\1_\\2", s)
    s = re.sub(r"([a-zA-Z])(\\d+)", r"\\1_\\2", s)
    return s.lower()
"""


PREVIEW_DOC = (
    "{what} of Minecraft Preview releases. They require `features.preview`\n"
    "    in anvilconfig.json."
)


def fetch(tag: str | None, name: str) -> list[dict]:
    """The metadata's items, none without a tag."""
    if tag is None:
        return []
    with urlopen(METADATA_URL.format(tag=tag, name=name)) as response:
        return json.load(response)["data_items"]


def split(release: list[str], preview: list[str]) -> tuple[list[str], list[str]]:
    """The public ids, in the release's order, and the beta ids, sorted: what the preview
    adds to the release, and the release's `EXPERIMENTAL_IN_RELEASE` ids."""
    public = [i for i in release if i not in EXPERIMENTAL_IN_RELEASE]
    known = set(public)
    beta = {i for i in [*release, *preview] if i not in known}
    return public, sorted(beta)


def id_list(name: str, identifiers: list[str], doc: str | None = None) -> str:
    """A function returning a list of ids."""
    listed = "".join(f'        "{i}",\n' for i in identifiers)
    doc = f'    """{doc}"""\n' if doc else ""
    return f"def {name}() -> list[str]:\n{doc}    return [\n{listed}    ]\n"


def pascal(identifier: str) -> str:
    return "".join(
        part[:1].upper() + part[1:] for part in identifier.split(":")[-1].split("_")
    )


def snake(name: str) -> str:
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    name = re.sub(r"([a-z\d])([A-Z])", r"\1_\2", name)
    name = re.sub(r"([a-zA-Z])(\d+)", r"\1_\2", name)
    return name.lower()


def keyword(state: str) -> str:
    return state.replace(":", "_")


def literal(values: list) -> str:
    return f"Literal[{', '.join(json.dumps(value) for value in values)}]"


def state_type(state: dict) -> str:
    values = [value["value"] for value in state["values"]]
    if state["type"] == "bool":
        return "bool"
    return literal(sorted(values) if state["type"] == "int" else values)


def enum(
    name: str,
    doc: str,
    values: list[str] | dict[str, str],
    base: str = "StrEnum",
    preview_values: set[str] | None = None,
) -> str:
    if isinstance(values, list):
        values = {pascal(value): value for value in values}
    preview_set = preview_values or set()
    lines = []
    for member, value in values.items():
        if value in preview_set:
            lines.append(f'    {member} = preview_member("{value}")')
        else:
            lines.append(f'    {member} = "{value}"')
    members = "\n".join(lines)
    return f'class {name}({base}):\n    """{doc}"""\n\n{members or "    pass"}\n'


def name_map(identifiers: list[str]) -> dict[str, str]:
    """Factory names whose identifier can't be derived back from the name."""
    return {pascal(i): i for i in identifiers if f"minecraft:{snake(pascal(i))}" != i}


def factory_module(
    descriptor: str,
    make: str,
    mapping: dict[str, str],
    module: str,
    ids: str,
    label: str,
) -> str:
    """A factory module over `vanilla_{ids}_ids()` and `preview_vanilla_{ids}_ids()`."""
    return f"""import re

from anvil.lib.config import require_preview
from {module} import {descriptor}

_NAMES: dict[str, str] = {json.dumps(mapping, indent=4)}


{SNAKE}

def _make_factory(name: str, *, preview_only: bool = False):
    identifier = _NAMES.get(name, f"minecraft:{{_to_snake(name)}}")

    def factory() -> {descriptor}:
        if preview_only:
            require_preview(f"{label}.{{name}}")
        return {make}

    factory.__name__ = name
    factory.__qualname__ = name
    factory.__doc__ = (
        f"[PREVIEW] Factory for {{identifier}}"
        if preview_only
        else f"Factory for {{identifier}}"
    )
    return factory


def __getattr__(name: str):
    from anvil.api.vanilla.{ids} import preview_vanilla_{ids}_ids, vanilla_{ids}_ids

    if name.startswith("_"):
        raise AttributeError(f"module {{__name__!r}} has no attribute {{name!r}}")
    identifier = _NAMES.get(name, f"minecraft:{{_to_snake(name)}}")
    if identifier in vanilla_{ids}_ids():
        preview_only = False
    elif identifier in preview_vanilla_{ids}_ids():
        preview_only = True
    else:
        raise AttributeError(f"module {{__name__!r}} has no attribute {{name!r}}")
    func = _make_factory(name, preview_only=preview_only)
    globals()[name] = func
    return func
"""


def potion_signature() -> str:
    return f"""def Potion(
    potion_addition: {literal(POTION_TYPES)} | None = None,
) -> Identifier"""


def block_metadata(tag: str | None) -> tuple[dict[str, dict], list[dict]]:
    """The block states by name and the blocks, none without a tag."""
    if tag is None:
        return {}, []
    with urlopen(METADATA_URL.format(tag=tag, name="blocks")) as response:
        metadata = json.load(response)
    blocks = metadata["data_items"]
    identifiers = [block["name"] for block in blocks]
    if name_map(identifiers):
        raise ValueError(f"Block names don't round trip: {name_map(identifiers)}")
    return {state["name"]: state for state in metadata["block_properties"]}, blocks


def block_stub(
    keys_doc: str,
    keys: list[str],
    blocks: list[dict],
    states: dict[str, dict],
    preview_ids: set[str] | None = None,
    state_docs: dict[str, str] | None = None,
) -> str:
    """The typed factories of the blocks, after an enum of the state keys `keys`."""
    preview_set = preview_ids or set()
    state_docs = state_docs or {}
    stub = [
        "from enum import StrEnum",
        "from typing import Literal, TypedDict, Unpack",
        "",
        "from anvil.api.blocks.descriptor import BlockDescriptor",
        "from anvil.lib.jsonmodel import Identifier",
        "",
        enum("BlockStateKeys", keys_doc, {pascal(keyword(s)): s for s in keys}),
    ]
    for block in blocks:
        if block["properties"]:
            stub.append(f"class {pascal(block['name'])}States(TypedDict, total=False):")
            if block["name"] in state_docs:
                stub += [f'    """{state_docs[block["name"]]}"""', ""]
            for state in sorted(p["name"] for p in block["properties"]):
                stub.append(f"    {keyword(state)}: {state_type(states[state])} | None")
            stub.append("")
    for block in blocks:
        name = pascal(block["name"])
        if block["name"] in preview_set:
            doc = "[PREVIEW] Requires features.preview."
        else:
            doc = state_docs.get(block["name"])
        if block["properties"]:
            sig = f"def {name}(**states: Unpack[{name}States]) -> Identifier | BlockDescriptor:"
        else:
            sig = f"def {name}() -> Identifier:"
        if doc:
            stub.append(sig)
            stub.append(f'    """{doc}"""')
            stub.append("")
        else:
            stub.append(f"{sig} ...")
    return "\n".join(stub) + "\n"


def block_factories(keys: dict[str, str], preview_states: dict[str, list[str]]) -> str:
    """The unified block factory module covering release and preview blocks and preview states."""
    preview_lines = "".join(
        f"    {json.dumps(block)}: frozenset({{{', '.join(json.dumps(s) for s in states)}}}),\n"
        for block, states in sorted(preview_states.items())
    )
    return f"""import re
from typing import Any

from anvil.api.blocks.descriptor import BlockDescriptor
from anvil.lib.config import require_preview
from anvil.lib.jsonmodel import Identifier

_PREVIEW_STATES: dict[str, frozenset[str]] = {{
{preview_lines}}}

_STATE_KEYS: dict[str, str] = {json.dumps(keys, indent=4)}


{SNAKE}

def _make_factory(name: str, *, preview_only: bool = False):
    identifier = f"minecraft:{{_to_snake(name)}}"
    preview_states = _PREVIEW_STATES.get(identifier, frozenset())

    def factory(**states: Any) -> Identifier | BlockDescriptor:
        if preview_only:
            require_preview(f"MinecraftBlockTypes.{{name}}")
        states = {{_STATE_KEYS.get(k, k): v for k, v in states.items() if v is not None}}
        if preview_states:
            for key in states:
                if key in preview_states:
                    require_preview(f"MinecraftBlockTypes.{{name}}({{key}})")
        block_id = Identifier.parse(identifier, vanilla=True)
        if states:
            return BlockDescriptor(name=block_id, states=states)
        return block_id

    factory.__name__ = name
    factory.__qualname__ = name
    factory.__doc__ = (
        f"[PREVIEW] Factory for {{identifier}}"
        if preview_only
        else f"Factory for {{identifier}}"
    )
    return factory


def __getattr__(name: str):
    from anvil.api.vanilla.blocks import preview_vanilla_block_ids, vanilla_block_ids

    if name.startswith("_"):
        raise AttributeError(f"module {{__name__!r}} has no attribute {{name!r}}")
    identifier = f"minecraft:{{_to_snake(name)}}"
    if identifier in vanilla_block_ids():
        preview_only = False
    elif identifier in preview_vanilla_block_ids():
        preview_only = True
    else:
        raise AttributeError(f"module {{__name__!r}} has no attribute {{name!r}}")
    func = _make_factory(name, preview_only=preview_only)
    globals()[name] = func
    return func
"""


def blocks(tag: str, preview: str | None, files: dict[str, str]) -> None:
    states, release_blocks = block_metadata(tag)
    preview_states, preview_blocks = block_metadata(preview)
    identifiers, preview_ids = split(
        [block["name"] for block in release_blocks],
        [block["name"] for block in preview_blocks],
    )
    public = set(identifiers)
    release_list = [block for block in release_blocks if block["name"] in public]
    every = {block["name"]: block for block in [*release_blocks, *preview_blocks]}
    every_states = {**states, **preview_states}

    changed_states: dict[str, list[str]] = {}
    merged_blocks = []
    for block in release_list:
        updated = dict(block)
        if block["name"] in every and preview:
            preview_block = next(
                (b for b in preview_blocks if b["name"] == block["name"]), None
            )
            if preview_block is not None:
                old = {p["name"] for p in block["properties"]}
                new = sorted(
                    p["name"]
                    for p in preview_block["properties"]
                    if p["name"] not in old
                )
                if new:
                    changed_states[block["name"]] = new
                    updated["properties"] = preview_block["properties"]
        merged_blocks.append(updated)
    merged_blocks.extend(every[i] for i in preview_ids)

    state_docs = {
        block: f"Preview-only states (require features.preview): {', '.join(f'`{s}`' for s in names)}."
        for block, names in changed_states.items()
    }
    files["factories/minecraft_blocks.pyi"] = block_stub(
        "Every vanilla block state name.",
        sorted(every_states),
        merged_blocks,
        every_states,
        preview_ids=set(preview_ids),
        state_docs=state_docs,
    )
    files["factories/minecraft_blocks.py"] = block_factories(
        {keyword(s): s for s in sorted(every_states) if ":" in s},
        changed_states,
    )
    files["blocks.py"] = (
        "from enum import StrEnum\n\n\n"
        + id_list("vanilla_block_ids", identifiers)
        + "\n\n"
        + id_list(
            "preview_vanilla_block_ids",
            preview_ids,
            PREVIEW_DOC.format(what="The vanilla block ids"),
        )
        + "\n\n"
        + enum("MinecraftBlockTags", "Vanilla block tags.", BLOCK_TAGS)
    )


def simple_stub(identifiers: list[str], preview_ids: set[str] | None = None) -> str:
    """The typed factories of ids that take no arguments."""
    preview_set = preview_ids or set()
    stub = ["from anvil.lib.jsonmodel import Identifier", ""]
    for i in identifiers:
        if i in preview_set:
            stub.append(f"def {pascal(i)}() -> Identifier:")
            stub.append('    """[PREVIEW] Requires features.preview."""')
            stub.append("")
        else:
            stub.append(f"def {pascal(i)}() -> Identifier: ...")
    return "\n".join(stub) + "\n"


def items(tag: str, preview: str | None, files: dict[str, str]) -> None:
    identifiers, preview_ids = split(
        [item["name"] for item in fetch(tag, "items")],
        [item["name"] for item in fetch(preview, "items")],
    )
    preview_set = set(preview_ids)
    all_ids = [*identifiers, *preview_ids]
    stub = [
        "from typing import Literal",
        "",
        "from anvil.lib.jsonmodel import Identifier",
        "",
    ]
    for identifier in all_ids:
        if identifier == "minecraft:potion":
            stub.append(potion_signature() + ": ...")
        elif identifier in preview_set:
            stub.append(f"def {pascal(identifier)}() -> Identifier:")
            stub.append('    """[PREVIEW] Requires features.preview."""')
            stub.append("")
        else:
            stub.append(f"def {pascal(identifier)}() -> Identifier: ...")
    files["factories/minecraft_items.pyi"] = "\n".join(stub) + "\n"

    runtime = factory_module(
        "Identifier",
        "Identifier.parse(identifier, vanilla=True)",
        name_map(all_ids),
        "anvil.lib.jsonmodel",
        "items",
        "MinecraftItemTypes",
    )
    runtime = runtime.replace(
        "import re\n",
        "import re\nfrom typing import Literal\n",
        1,
    ).replace(
        "\n\n_NAMES",
        f"""


{potion_signature()}:
    if potion_addition is not None:
        return Identifier.parse(
            "minecraft:potion_type", vanilla=True, data=potion_addition
        )
    return Identifier.parse("minecraft:potion", vanilla=True)


_NAMES""",
        1,
    )
    files["factories/minecraft_items.py"] = runtime
    files["items.py"] = (
        "from anvil.lib.jsonmodel.enums import PreviewStrEnum, preview_member\n\n\n"
        + id_list("vanilla_items_ids", [*identifiers, "minecraft:potion_type"])
        + "\n\n"
        + id_list(
            "preview_vanilla_items_ids",
            preview_ids,
            PREVIEW_DOC.format(what="The vanilla item ids"),
        )
        + "\n\n"
        + enum(
            "MinecraftItemTags",
            "Vanilla item tags.",
            [*ITEM_TAGS, *PREVIEW_ITEM_TAGS],
            base="PreviewStrEnum",
            preview_values=set(PREVIEW_ITEM_TAGS),
        )
    )


def entities(tag: str, preview: str | None, files: dict[str, str]) -> None:
    identifiers, preview_ids = split(
        [entity["name"] for entity in fetch(tag, "entities")],
        [entity["name"] for entity in fetch(preview, "entities")],
    )
    all_ids = [*identifiers, *preview_ids]
    files["factories/minecraft_entities.pyi"] = simple_stub(
        all_ids, preview_ids=set(preview_ids)
    )
    files["factories/minecraft_entities.py"] = factory_module(
        "Identifier",
        "Identifier.parse(identifier, vanilla=True)",
        name_map(all_ids),
        "anvil.lib.jsonmodel",
        "entities",
        "MinecraftEntityTypes",
    )
    files["entities.py"] = (
        id_list("vanilla_entities_ids", identifiers)
        + "\n\n"
        + id_list(
            "preview_vanilla_entities_ids",
            preview_ids,
            PREVIEW_DOC.format(what="The vanilla entity ids"),
        )
    )


def fetch_atlas(tag: str, name: str) -> dict[str, dict]:
    """The `texture_data` of a vanilla atlas. The files start with `//` comment lines,
    which JSON doesn't allow."""
    with urlopen(ATLAS_URL.format(tag=tag, name=name)) as response:
        text = response.read().decode("utf-8-sig")
    return json.loads(re.sub(r"^\s*//.*$", "", text, flags=re.MULTILINE))[
        "texture_data"
    ]


def unique_members(names: dict[str, str]) -> dict[str, str]:
    """Checks that each enum member is a valid name that no other value takes."""
    seen: dict[str, str] = {}
    for value, member in names.items():
        if not member.isidentifier() or member in seen:
            raise ValueError(
                f"'{value}' gives the member '{member}', which is not a valid name or "
                f"is taken by '{seen.get(member)}'."
            )
        seen[member] = value
    return names


def atlas_enum(name: str, doc: str, atlas: dict[str, dict]) -> str:
    """An enum of the atlas's short names."""
    members = unique_members({short: pascal(short) for short in sorted(atlas)})
    lines = [f'    {member} = "{short}"' for short, member in members.items()]
    return f'class {name}(StrEnum):\n    """{doc}"""\n\n' + "\n".join(lines) + "\n"


def textures(tag: str, files: dict[str, str]) -> None:
    files["textures.py"] = (
        "from enum import StrEnum\n\n\n"
        + atlas_enum(
            "MinecraftTerrainTextures",
            "Vanilla terrain atlas short names, for block faces.",
            fetch_atlas(tag, "terrain_texture"),
        )
        + "\n\n"
        + atlas_enum(
            "MinecraftItemTextures",
            "Vanilla item atlas short names, for item icons.",
            fetch_atlas(tag, "item_texture"),
        )
    )


def members(tag: str | None, name: str) -> dict[str, str]:
    """Mojang gives a `value` where the identifier differs from the name, such as
    `minecraft:bow_infinity` written as `minecraft:infinity`."""
    return {
        pascal(entry["name"]): entry.get("value", entry["name"])
        for entry in fetch(tag, name)
    }


def split_members(
    tag: str, preview: str | None, name: str
) -> tuple[dict[str, str], dict[str, str]]:
    """The public members and the beta ones, as `split` sorts their values."""
    every = {**members(tag, name), **members(preview, name)}
    public, beta = split(list(members(tag, name).values()), list(every.values()))
    by_value = {value: member for member, value in every.items()}
    return (
        {by_value[value]: value for value in public},
        {by_value[value]: value for value in beta},
    )


def write(files: dict[str, str], root: Path) -> None:
    try:
        import black
    except ImportError:
        black = None
    shutil.rmtree(root, ignore_errors=True)
    for relative, source in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if black and source:
            source = black.format_str(
                source, mode=black.Mode(is_pyi=path.suffix == ".pyi")
            )
        path.write_bytes(source.replace("\n", "\r\n").encode("utf-8"))
        print(f"Wrote {path}")


INIT = '''"""Vanilla data from Mojang/bedrock-samples {tag}.

Import everything vanilla from here, e.g. `from anvil.api.vanilla import MinecraftItemTypes`.
"""

from .biomes import MinecraftBiomeTags, MinecraftBiomeTypes
from .blocks import MinecraftBlockTags, preview_vanilla_block_ids, vanilla_block_ids
from .effects import (
    MinecraftEffects,
    MinecraftPotionEffectTypes,
    MinecraftPotionLiquidTypes,
)
from .enchantments import MinecraftEnchantments
from .entities import preview_vanilla_entities_ids, vanilla_entities_ids
from .factories import minecraft_blocks as MinecraftBlockTypes
from .factories import minecraft_entities as MinecraftEntityTypes
from .factories import minecraft_items as MinecraftItemTypes
from .features import MinecraftStructureTypes
from .items import MinecraftItemTags, preview_vanilla_items_ids, vanilla_items_ids
from .textures import (
    MinecraftItemTextures,
    MinecraftTerrainTextures,
)

__all__ = [
    "MinecraftBiomeTags",
    "MinecraftBiomeTypes",
    "MinecraftBlockTags",
    "MinecraftBlockTypes",
    "MinecraftEffects",
    "MinecraftEnchantments",
    "MinecraftEntityTypes",
    "MinecraftItemTags",
    "MinecraftItemTextures",
    "MinecraftItemTypes",
    "MinecraftPotionEffectTypes",
    "MinecraftPotionLiquidTypes",
    "MinecraftStructureTypes",
    "MinecraftTerrainTextures",
    "preview_vanilla_block_ids",
    "preview_vanilla_entities_ids",
    "preview_vanilla_items_ids",
    "vanilla_block_ids",
    "vanilla_entities_ids",
    "vanilla_items_ids",
]
'''


def main() -> None:
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    tag = sys.argv[1]
    preview = sys.argv[2] if len(sys.argv) == 3 else None
    files = {
        "__init__.py": INIT.format(tag=tag),
        "factories/__init__.py": "",
    }
    blocks(tag, preview, files)
    items(tag, preview, files)
    entities(tag, preview, files)

    biomes, preview_biomes = split_members(tag, preview, "biomes")
    files["biomes.py"] = (
        "from enum import StrEnum\n\n"
        "from anvil.lib.jsonmodel.enums import PreviewStrEnum, preview_member\n\n\n"
        + enum(
            "MinecraftBiomeTypes",
            "Vanilla biome identifiers.",
            {**biomes, **preview_biomes},
            base="PreviewStrEnum",
            preview_values=set(preview_biomes.values()),
        )
        + "\n\n"
        + enum("MinecraftBiomeTags", "Vanilla biome tags.", BIOME_TAGS)
    )

    effects, preview_effects = split_members(tag, preview, "effects")
    files[
        "effects.py"
    ] = "from enum import StrEnum\n\n" "from anvil.lib.jsonmodel.enums import PreviewStrEnum, preview_member\n\n\n" + enum(
        "MinecraftPotionEffectTypes", "Vanilla potion types.", POTION_EFFECT_TYPES
    ) + "\n\n" + enum(
        "MinecraftPotionLiquidTypes",
        "Vanilla potion deliveries.",
        POTION_LIQUID_TYPES,
    ) + "\n\n" + enum(
        "MinecraftEffects",
        "Vanilla effect identifiers.",
        {**effects, **preview_effects},
        base="PreviewStrEnum",
        preview_values=set(preview_effects.values()),
    )

    files["enchantments.py"] = "from enum import StrEnum\n\n\n" + enum(
        "MinecraftEnchantments",
        "Vanilla enchantment identifiers.",
        members(tag, "enchantments"),
    )
    files["features.py"] = "from enum import StrEnum\n\n\n" + enum(
        "MinecraftStructureTypes",
        "Vanilla structure identifiers.",
        members(tag, "features"),
    )
    textures(tag, files)
    write(files, VANILLA)


if __name__ == "__main__":
    main()
