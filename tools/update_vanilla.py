"""Builds `anvil.api.vanilla` and `anvil.beta.vanilla` from scratch out of the vanilla
metadata in Mojang's bedrock-samples repository, at a release tag chosen by hand, and
optionally a preview tag for the content of Minecraft beta (preview) releases.

```
python tools/update_vanilla.py v1.26.60.5
python tools/update_vanilla.py v1.26.60.5 v1.27.0.20-preview
```

Both modules are deleted and rewritten on every run. Mojang's metadata has no tags or
potion types, so those lists are kept by hand below.

Beta content goes to `anvil.beta.vanilla` only, never into the release lists: what the
preview has and the release lacks, plus `EXPERIMENTAL_IN_RELEASE`, the experimental
content that the release metadata already lists. A public block whose preview adds state
keys gets a beta factory too, with every state.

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
BETA_VANILLA = SRC / "beta" / "vanilla"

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

# Beta item tags, which the metadata lacks too.
BETA_ITEM_TAGS = [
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


BETA_DOC = (
    "{what} of Minecraft beta (preview) releases. They need\n"
    "    `features.experimental` in anvilconfig.json."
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
    name: str, doc: str, values: list[str] | dict[str, str], base: str = "StrEnum"
) -> str:
    if isinstance(values, list):
        values = {pascal(value): value for value in values}
    members = "\n".join(f'    {member} = "{value}"' for member, value in values.items())
    return f'class {name}({base}):\n    """{doc}"""\n\n{members or "    pass"}\n'


def beta_enum(name: str, what: str, values: list[str] | dict[str, str]) -> str:
    """An enum of Minecraft beta (preview) releases: exporting a member needs
    `features.experimental`."""
    return "from anvil.lib.jsonmodel.enums import BetaStrEnum\n\n\n" + enum(
        name, BETA_DOC.format(what=what), values, base="BetaStrEnum"
    )


def name_map(identifiers: list[str]) -> dict[str, str]:
    """Factory names whose identifier can't be derived back from the name."""
    return {pascal(i): i for i in identifiers if f"minecraft:{snake(pascal(i))}" != i}


def factory_module(
    descriptor: str,
    make: str,
    mapping: dict[str, str],
    module: str,
    ids: str,
    beta: str | None = None,
) -> str:
    """A factory module over the ids of `anvil.api.vanilla`'s `vanilla_{ids}_ids()`. With
    `beta`, the factories' name for errors, it is over `anvil.beta.vanilla`'s
    `beta_vanilla_{ids}_ids()` and each factory needs `features.experimental`."""
    if beta:
        ids_import = f"from anvil.beta.vanilla.{ids} import beta_vanilla_{ids}_ids"
        ids_function = f"beta_vanilla_{ids}_ids"
        config_import = "from anvil.lib.config import require_experimental\n"
        gate = f'        require_experimental(f"{beta}.{{name}}")\n'
        kind = ", of Minecraft beta (preview) releases"
    else:
        ids_import = f"from anvil.api.vanilla.{ids} import vanilla_{ids}_ids"
        ids_function = f"vanilla_{ids}_ids"
        config_import = gate = kind = ""
    return f"""import re

{config_import}from {module} import {descriptor}

_NAMES: dict[str, str] = {json.dumps(mapping, indent=4)}


{SNAKE}

def _make_factory(name: str):
    identifier = _NAMES.get(name, f"minecraft:{{_to_snake(name)}}")

    def factory() -> {descriptor}:
{gate}        return {make}

    factory.__name__ = name
    factory.__qualname__ = name
    factory.__doc__ = f"Factory for {{identifier}}{kind}"
    return factory


def __getattr__(name: str):
    {ids_import}

    identifier = _NAMES.get(name, f"minecraft:{{_to_snake(name)}}")
    if name.startswith("_") or identifier not in {ids_function}():
        raise AttributeError(f"module {{__name__!r}} has no attribute {{name!r}}")
    func = _make_factory(name)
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
    docs: dict[str, str] | None = None,
) -> str:
    """The typed factories of the blocks, after an enum of the state keys `keys`. `docs`
    gives a docstring to the states of some blocks."""
    docs = docs or {}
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
            if block["name"] in docs:
                stub += [f'    """{docs[block["name"]]}"""', ""]
            for state in sorted(p["name"] for p in block["properties"]):
                stub.append(f"    {keyword(state)}: {state_type(states[state])} | None")
            stub.append("")
    for block in blocks:
        name = pascal(block["name"])
        if block["properties"]:
            stub.append(
                f"def {name}(**states: Unpack[{name}States]) -> Identifier | BlockDescriptor: ..."
            )
        else:
            stub.append(f"def {name}() -> Identifier: ...")
    return "\n".join(stub) + "\n"


def block_factories(
    keys: dict[str, str], beta: bool = False, changed: list[str] | None = None
) -> str:
    """The block factory module. With `beta`, it is over `beta_vanilla_block_ids()` and
    the public blocks `changed` whose preview adds states, and each factory needs
    `features.experimental`."""
    if beta:
        config_import = "from anvil.lib.config import require_experimental\n"
        listed = "".join(f'    "{i}",\n' for i in changed or [])
        changed_list = (
            "# Public blocks that Minecraft beta (preview) releases give new states.\n"
            f"_CHANGED_BLOCKS: list[str] = [\n{listed}]\n\n"
        )
        gate = (
            '        require_experimental(f"MinecraftBetaBlockTypes.{factory_name}")\n'
        )
        kind = ", of Minecraft beta (preview) releases"
        ids_import = "from anvil.beta.vanilla.blocks import beta_vanilla_block_ids"
        ids = "beta_vanilla_block_ids() + _CHANGED_BLOCKS"
        factory_name = "    factory_name = name\n"
    else:
        config_import = changed_list = gate = kind = factory_name = ""
        ids_import = "from anvil.api.vanilla.blocks import vanilla_block_ids"
        ids = "vanilla_block_ids()"
    return f"""import re
from typing import Any

from anvil.api.blocks.descriptor import BlockDescriptor
{config_import}from anvil.lib.jsonmodel import Identifier

{changed_list}_STATE_KEYS: dict[str, str] = {json.dumps(keys, indent=4)}


{SNAKE}

def _make_factory(name: str):
{factory_name}    identifier = f"minecraft:{{_to_snake(name)}}"

    def factory(**states: Any) -> Identifier | BlockDescriptor:
{gate}        states = {{_STATE_KEYS.get(k, k): v for k, v in states.items() if v is not None}}
        name = Identifier.parse(identifier, vanilla=True)
        if states:
            return BlockDescriptor(name=name, states=states)
        return name

    factory.__name__ = name
    factory.__qualname__ = name
    factory.__doc__ = f"Factory for {{identifier}}{kind}"
    return factory


def __getattr__(name: str):
    {ids_import}

    if name.startswith("_") or f"minecraft:{{_to_snake(name)}}" not in {ids}:
        raise AttributeError(f"module {{__name__!r}} has no attribute {{name!r}}")
    func = _make_factory(name)
    globals()[name] = func
    return func
"""


def blocks(
    tag: str, preview: str | None, files: dict[str, str], beta_files: dict[str, str]
) -> None:
    states, release_blocks = block_metadata(tag)
    preview_states, preview_blocks = block_metadata(preview)
    identifiers, beta_ids = split(
        [block["name"] for block in release_blocks],
        [block["name"] for block in preview_blocks],
    )
    public = set(identifiers)
    blocks = [block for block in release_blocks if block["name"] in public]
    files["factories/minecraft_blocks.pyi"] = block_stub(
        "Every vanilla block state name.", sorted(states), blocks, states
    )
    files["factories/minecraft_blocks.py"] = block_factories(
        {keyword(s): s for s in sorted(states) if ":" in s}
    )
    files["blocks.py"] = (
        "from enum import StrEnum\n\n\n"
        + id_list("vanilla_block_ids", identifiers)
        + "\n\n"
        + enum("MinecraftBlockTags", "Vanilla block tags.", BLOCK_TAGS)
    )

    # Beta: the beta blocks, and the public blocks the preview gives new states.
    every = {block["name"]: block for block in [*release_blocks, *preview_blocks]}
    release = {block["name"]: block for block in blocks}
    every_states = {**states, **preview_states}
    changed, docs = [], {}
    for block in preview_blocks:
        if block["name"] not in release:
            continue
        old = {p["name"] for p in release[block["name"]]["properties"]}
        new = sorted(p["name"] for p in block["properties"] if p["name"] not in old)
        if new:
            changed.append(block)
            plural = "key" if len(new) == 1 else "keys"
            docs[block["name"]] = (
                f"Beta introduced the {' and '.join(new)} state {plural} for "
                f"{block['name'].split(':')[-1].replace('_', ' ')}."
            )
    beta_blocks = sorted(
        [every[i] for i in beta_ids] + changed, key=lambda block: block["name"]
    )
    used = sorted({p["name"] for block in beta_blocks for p in block["properties"]})
    beta_files["factories/minecraft_beta_blocks.pyi"] = block_stub(
        "Newly introduced state keys in the beta vanilla blocks.",
        sorted(set(every_states) - set(states)),
        beta_blocks,
        every_states,
        docs,
    )
    beta_files["factories/minecraft_beta_blocks.py"] = block_factories(
        {keyword(s): s for s in used if ":" in s},
        beta=True,
        changed=sorted(block["name"] for block in changed),
    )
    beta_files["blocks.py"] = id_list(
        "beta_vanilla_block_ids",
        beta_ids,
        BETA_DOC.format(what="The vanilla block ids"),
    )


def simple_stub(identifiers: list[str]) -> str:
    """The typed factories of ids that take no arguments."""
    stub = ["from anvil.lib.jsonmodel import Identifier", ""]
    stub += [f"def {pascal(i)}() -> Identifier: ..." for i in identifiers]
    return "\n".join(stub) + "\n"


def items(
    tag: str, preview: str | None, files: dict[str, str], beta_files: dict[str, str]
) -> None:
    identifiers, beta = split(
        [item["name"] for item in fetch(tag, "items")],
        [item["name"] for item in fetch(preview, "items")],
    )
    stub = [
        "from typing import Literal",
        "",
        "from anvil.lib.jsonmodel import Identifier",
        "",
    ]
    for identifier in identifiers:
        if identifier == "minecraft:potion":
            stub.append(potion_signature() + ": ...")
        else:
            stub.append(f"def {pascal(identifier)}() -> Identifier: ...")
    files["factories/minecraft_items.pyi"] = "\n".join(stub) + "\n"

    runtime = factory_module(
        "Identifier",
        "Identifier.parse(identifier, vanilla=True)",
        name_map(identifiers),
        "anvil.lib.jsonmodel",
        "items",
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
        "from enum import StrEnum\n\n\n"
        + id_list("vanilla_items_ids", [*identifiers, "minecraft:potion_type"])
        + "\n\n"
        + enum("MinecraftItemTags", "Vanilla item tags.", ITEM_TAGS)
    )

    beta_files["factories/minecraft_beta_items.pyi"] = simple_stub(beta)
    beta_files["factories/minecraft_beta_items.py"] = factory_module(
        "Identifier",
        "Identifier.parse(identifier, vanilla=True)",
        name_map(beta),
        "anvil.lib.jsonmodel",
        "items",
        beta="MinecraftBetaItemTypes",
    )
    beta_files["items.py"] = (
        beta_enum("MinecraftBetaItemTags", "Vanilla item tags", BETA_ITEM_TAGS)
        + "\n\n"
        + id_list(
            "beta_vanilla_items_ids", beta, BETA_DOC.format(what="The vanilla item ids")
        )
    )


def entities(
    tag: str, preview: str | None, files: dict[str, str], beta_files: dict[str, str]
) -> None:
    identifiers, beta = split(
        [entity["name"] for entity in fetch(tag, "entities")],
        [entity["name"] for entity in fetch(preview, "entities")],
    )
    files["factories/minecraft_entities.pyi"] = simple_stub(identifiers)
    files["factories/minecraft_entities.py"] = factory_module(
        "Identifier",
        "Identifier.parse(identifier, vanilla=True)",
        name_map(identifiers),
        "anvil.lib.jsonmodel",
        "entities",
    )
    files["entities.py"] = id_list("vanilla_entities_ids", identifiers)

    beta_files["factories/minecraft_beta_entities.pyi"] = simple_stub(beta)
    beta_files["factories/minecraft_beta_entities.py"] = factory_module(
        "Identifier",
        "Identifier.parse(identifier, vanilla=True)",
        name_map(beta),
        "anvil.lib.jsonmodel",
        "entities",
        beta="MinecraftBetaEntityTypes",
    )
    beta_files["entities.py"] = id_list(
        "beta_vanilla_entities_ids",
        beta,
        BETA_DOC.format(what="The vanilla entity ids"),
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
from .blocks import MinecraftBlockTags, vanilla_block_ids
from .effects import (
    MinecraftEffects,
    MinecraftPotionEffectTypes,
    MinecraftPotionLiquidTypes,
)
from .enchantments import MinecraftEnchantments
from .entities import vanilla_entities_ids
from .factories import minecraft_blocks as MinecraftBlockTypes
from .factories import minecraft_entities as MinecraftEntityTypes
from .factories import minecraft_items as MinecraftItemTypes
from .features import MinecraftStructureTypes
from .items import MinecraftItemTags, vanilla_items_ids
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
    "vanilla_block_ids",
    "vanilla_entities_ids",
    "vanilla_items_ids",
]
'''

BETA_INIT = '''"""Vanilla data of Minecraft beta (preview) releases, from Mojang/bedrock-samples {preview}
minus {tag}. All of it needs `features.experimental` in anvilconfig.json: a factory is
refused on call, an enum member on export.

Import it from here, e.g. `from anvil.beta.vanilla import MinecraftBetaItemTypes`.
"""

from .biomes import MinecraftBetaBiomeTypes
from .blocks import beta_vanilla_block_ids
from .effects import MinecraftBetaEffects
from .entities import beta_vanilla_entities_ids
from .factories import minecraft_beta_blocks as MinecraftBetaBlockTypes
from .factories import minecraft_beta_entities as MinecraftBetaEntityTypes
from .factories import minecraft_beta_items as MinecraftBetaItemTypes
from .items import MinecraftBetaItemTags, beta_vanilla_items_ids

__all__ = [
    "MinecraftBetaBiomeTypes",
    "MinecraftBetaBlockTypes",
    "MinecraftBetaEffects",
    "MinecraftBetaEntityTypes",
    "MinecraftBetaItemTags",
    "MinecraftBetaItemTypes",
    "beta_vanilla_block_ids",
    "beta_vanilla_entities_ids",
    "beta_vanilla_items_ids",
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
    beta_files = {
        "__init__.py": BETA_INIT.format(tag=tag, preview=preview or tag),
        "factories/__init__.py": "",
    }
    blocks(tag, preview, files, beta_files)
    items(tag, preview, files, beta_files)
    entities(tag, preview, files, beta_files)

    biomes, beta_biomes = split_members(tag, preview, "biomes")
    files["biomes.py"] = (
        "from enum import StrEnum\n\n\n"
        + enum("MinecraftBiomeTypes", "Vanilla biome identifiers.", biomes)
        + "\n\n"
        + enum("MinecraftBiomeTags", "Vanilla biome tags.", BIOME_TAGS)
    )
    beta_files["biomes.py"] = beta_enum(
        "MinecraftBetaBiomeTypes", "Vanilla biome identifiers", beta_biomes
    )

    effects, beta_effects = split_members(tag, preview, "effects")
    files["effects.py"] = (
        "from enum import StrEnum\n\n\n"
        + enum(
            "MinecraftPotionEffectTypes", "Vanilla potion types.", POTION_EFFECT_TYPES
        )
        + "\n\n"
        + enum(
            "MinecraftPotionLiquidTypes",
            "Vanilla potion deliveries.",
            POTION_LIQUID_TYPES,
        )
        + "\n\n"
        + enum("MinecraftEffects", "Vanilla effect identifiers.", effects)
    )
    beta_files["effects.py"] = beta_enum(
        "MinecraftBetaEffects", "Vanilla effect identifiers", beta_effects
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
    write(beta_files, BETA_VANILLA)


if __name__ == "__main__":
    main()
