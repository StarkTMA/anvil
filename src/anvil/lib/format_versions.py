MANIFEST_VERSION: int = 3
WORLD_TEMPLATE_MANIFEST_VERSION: int = 2
MANIFEST_BUILD: str = "1.26.70"
MANIFEST_BUILD_PREVIEW: str = "1.27.0"


MODULE_MINECRAFT_SERVER: str = "2.12.0"
MODULE_MINECRAFT_SERVER_EXPERIMENTAL: str = "2.13.0-beta"
MODULE_MINECRAFT_SERVER_PREVIEW: str = "2.12.0"
MODULE_MINECRAFT_SERVER_PREVIEW_EXPERIMENTAL: str = "2.13.0-beta"

MODULE_MINECRAFT_SERVER_UI: str = "2.4.0"
MODULE_MINECRAFT_SERVER_UI_EXPERIMENTAL: str = "2.5.0-beta"
MODULE_MINECRAFT_SERVER_UI_PREVIEW: str = "2.4.0"
MODULE_MINECRAFT_SERVER_UI_PREVIEW_EXPERIMENTAL: str = "2.5.0-beta"

MODULE_MINECRAFT_VANILLA_DATA_PREVIEW: str = "1.26.70-preview.26"

MODULE_MINECRAFT_SERVER_EDITOR: str = "0.1.0"
MODULE_MINECRAFT_SERVER_GAMETEST: str = "1.0.0"
MODULE_MINECRAFT_SERVER_GRAPHICS: str = "1.0.0"


SERVER_SOUND_DEFINITIONS_VERSION: str = "1.26.60"
FOG_VERSION: str = "1.21.0"
SPAWN_RULES_VERSION: str = "1.8.0"
PBR_SETTINGS_VERSION: str = "1.21.80"
LIGHTING_SETTINGS_VERSION: str = "1.21.80"
SHADOW_SETTINGS_VERSION: str = "1.21.80"
ATMOSPHERE_SETTINGS_VERSION: str = "1.21.40"
PBR_FALLBACK_SETTINGS_VERSION: str = "1.21.40"
COLOR_GRADING_SETTINGS_VERSION: str = "1.21.90"
WATER_SETTINGS_VERSION: str = "1.21.120"
LOCAL_LIGHTING_SETTINGS_VERSION: str = "1.21.120"


ANIMATION_CONTROLLERS_VERSION: str = "1.10.0"
BP_ANIMATION_VERSION: str = "1.10.0"
RP_ANIMATION_VERSION: str = "1.10.0"
RENDER_CONTROLLER_VERSION: str = "1.10.0"
GEOMETRY_VERSION: str = "1.26.0"
VOXEL_SHAPE_VERSION: str = "1.21.110"
MATERIALS_VERSION: str = "1.0.0"
CAMERA_PRESET_VERSION: str = "1.21.0"
AIM_ASSIST_VERSION: str = "1.21.70"
BLOCK_CULLING_VERSION: str = "1.20.80"
TEXTURE_SET_VERSION: str = "1.21.30"


BLOCK_JSON_FORMAT_VERSION: str = "1.21.40"
CRAFTING_ITEMS_CATALOG: str = "1.21.60"
DIALOGUE_VERSION: str = "1.18.0"
DIMENSION_VERSION: str = "1.26.50"
LOOT_TABLE_VERSION: str = "1.26.60"
POI_VERSION: str = "1.26.40"


def build_version() -> str:
    """The format version of the files that follow the Minecraft build: entities, blocks,
    items, recipes, sound definitions, jigsaw structures, biomes, features, feature rules and
    cubemaps. `MANIFEST_BUILD_PREVIEW` when `features.preview` is on, `MANIFEST_BUILD`
    otherwise."""
    from anvil.lib.config import CONFIG

    if CONFIG._PREVIEW:
        return MANIFEST_BUILD_PREVIEW
    return MANIFEST_BUILD


def script_module_versions(
    preview: bool | None = None, experimental: bool | None = None
) -> tuple[str, str]:
    """The `(@minecraft/server, @minecraft/server-ui)` versions for `(preview, experimental)`.

    - Release stable (`preview=False, experimental=False`): stable release modules.
    - Release experimental (`preview=False, experimental=True`): release `-beta` modules.
    - Preview stable (`preview=True, experimental=False`): preview RC/stable modules.
    - Preview experimental (`preview=True, experimental=True`): preview `-beta` modules.
    """
    from anvil.lib.config import CONFIG

    is_preview = CONFIG._PREVIEW if preview is None else preview
    is_experimental = CONFIG._EXPERIMENTAL if experimental is None else experimental
    if is_preview and is_experimental:
        return (
            MODULE_MINECRAFT_SERVER_PREVIEW_EXPERIMENTAL,
            MODULE_MINECRAFT_SERVER_UI_PREVIEW_EXPERIMENTAL,
        )
    if is_preview:
        return MODULE_MINECRAFT_SERVER_PREVIEW, MODULE_MINECRAFT_SERVER_UI_PREVIEW
    if is_experimental:
        return (
            MODULE_MINECRAFT_SERVER_EXPERIMENTAL,
            MODULE_MINECRAFT_SERVER_UI_EXPERIMENTAL,
        )
    return MODULE_MINECRAFT_SERVER, MODULE_MINECRAFT_SERVER_UI
