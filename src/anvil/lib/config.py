import copy
import re
import sys
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import MISSING, dataclass, field, fields, replace
from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Any

import click
import orjson

from anvil.__version__ import __version__
from anvil.lib.format_versions import MANIFEST_BUILD
from anvil.lib.lib import (
    PREVIEW_COM_MOJANG,
    RELEASE_COM_MOJANG,
    AnvilDisplay,
    AnvilValidator,
)
from anvil.lib.reports import ReportCollector


class ConfigSection(StrEnum):
    """The sections of `anvilconfig.json`.

    - `package`: what the project is: its namespace, names, descriptions and target.
    - `manifest`: what the pack manifests carry: the release version and the UUIDs.
    - `features`: what the project's content uses: Script API, Script UI, PBR,
      Minecraft Preview, experimental features and the world's random seed.
    - `build`: how the project is built and exported.
    - `anvil`: what Anvil records on its own: the last version check and the latest
      vanilla version it found.
    """

    PACKAGE = "package"
    MANIFEST = "manifest"
    FEATURES = "features"
    BUILD = "build"
    ANVIL = "anvil"


class ConfigOption(StrEnum):
    """Configuration options available in the anvil config file.

    Defines all the configuration keys that can be set in various sections
    of the configuration file.
    """

    VANILLA_VERSION = "vanilla_version"
    ANVIL_VERSION = "anvil_version"
    COMPANY = "company"
    NAMESPACE = "namespace"
    PROJECT_NAME = "project_name"
    DISPLAY_NAME = "display_name"
    PROJECT_DESCRIPTION = "project_description"
    RESOURCE_DESCRIPTION = "resource_description"
    BEHAVIOUR_DESCRIPTION = "behavior_description"

    TARGET = "target"

    RELEASE = "release"
    BP_UUID = "bp_uuid"
    RP_UUID = "rp_uuid"
    PACK_UUID = "pack_uuid"

    SCRIPT_API = "scriptapi"
    SCRIPT_UI = "scriptui"
    PBR = "pbr"
    RANDOM_SEED = "random_seed"
    LAST_CHECK = "last_check"
    EXPERIMENTAL = "experimental"
    STRICT_RULES = "strict_rules"
    SCRIPT_MODULE_UUID = "script_module_uuid"
    DATA_MODULE_UUID = "data_module_uuid"
    RESOURCE_MODULE_UUID = "resource_module_uuid"
    PREVIEW = "preview"
    ENTRY_POINT = "entry_point"
    JS_BUNDLE_SCRIPT = "js_bundle_script"
    MINIFY = "minify"
    BRARCHIVE = "brarchive"
    ADD_STAMP = "add_stamp"
    EXPORT_TARGET = "export_target"
    MCADDON = "mcaddon"
    MCWORLD = "mcworld"
    ZIP = "zip"
    TECH_NOTES = "tech_notes"
    ADDON_TAG = "addon_tag"
    OVERLAY = "overlay"


class Pack(StrEnum):
    """The packs an Anvil project writes files to."""

    RP = "resource_pack"
    BP = "behavior_pack"


class ConfigPackageTarget(StrEnum):
    """Package target types for anvil projects.

    Defines the types of packages that can be created.
    """

    WORLD = "world"
    ADDON = "addon"


class ConfigExportTarget(StrEnum):
    """Where Anvil exports development packs.

    - `release`: Minecraft Bedrock release `com.mojang` folder (Windows).
    - `preview`: Minecraft Bedrock Preview `com.mojang` folder (Windows).
    - `local`: the project's local `output/com.mojang` folder.
    """

    RELEASE = "release"
    PREVIEW = "preview"
    LOCAL = "local"


CONFIG_FILE = Path("anvilconfig.json")
"""The project's config file, in the current folder."""


class Config:
    """A class used to read and write to the config.ini file."""

    def __init__(self, allow_missing: bool = False) -> None:
        """Initializes a Config object."""
        self._config: dict[str, Any] = {}
        if CONFIG_FILE.exists():
            self._config = orjson.loads(CONFIG_FILE.read_bytes())
        elif not allow_missing:
            click.echo(
                click.style(
                    "Not a valid anvil project. run 'anvil --help' for more info.",
                    fg="red",
                )
            )
            exit(1)

    def save(self):
        """Saves the anvilconfig.json file."""
        with CONFIG_FILE.open("wb") as f:
            f.write(
                orjson.dumps(
                    self._config, option=orjson.OPT_INDENT_2 | orjson.OPT_NON_STR_KEYS
                )
            )

    def add_section(self, section: str) -> None:
        """Adds a section to the anvilconfig.json file.

        Args:
            section (str): The section to add.
        """
        self._config[section] = {}

    def has_section(self, section: str) -> bool:
        """Checks if a section exists in the anvilconfig.json file.

        Args:
            section (str): The section to check.

        Returns:
            bool: True if the section exists, False otherwise.
        """
        return section in self._config

    def to_dict(self) -> dict[str, Any]:
        """Returns a deep copy of the raw config dictionary."""
        return copy.deepcopy(self._config)

    def add_option(
        self,
        section: str,
        option: str,
        value: str | bool | int | float | list[str | bool | int | float],
        *,
        save: bool = True,
    ) -> None:
        """Sets a value in the anvilconfig.json file.

        Args:
            section (str): The section to set the value in.
            option (str): The option to set the value in.
            value (Any): The value to set.
            save (bool, optional): Whether to persist immediately to disk. Defaults to True.
        """
        if not self.has_section(section):
            self.add_section(section)

        self._config[section][option] = value
        if save:
            self.save()

    def has_option(self, section: str, option: str) -> bool:
        """Checks if an option exists in the anvilconfig.json file.

        Args:
            section (str): The section to check the option in.
            option (str): The option to check.

        Returns:
            bool: True if the option exists, False otherwise.
        """
        section_data = self._config.get(section)
        return isinstance(section_data, dict) and option in section_data

    def get_option(
        self, section: ConfigSection, option: ConfigOption, default: Any = MISSING
    ) -> Any:
        """Gets a value from the anvilconfig.json file.

        Args:
            section (ConfigSection): The section to get the value from.
            option (ConfigOption): The option to get the value from.
            default (Any, optional): Value returned when the section or option is missing.

        Returns:
            Any: The value of the option.
        """
        if default is MISSING:
            return self._config[section][option]
        return self._config.get(section, {}).get(option, default)


def _initials(project_name: str) -> str:
    return "".join(x[0] for x in project_name.split("_")).upper()


NAMESPACE_PATTERN = re.compile(r"(?!minecraft$)[a-z][a-z0-9_]{0,7}")
"""A project namespace: 1 to 8 lowercase letters, digits or `_`, starting with a letter, and
not `minecraft`."""

PROJECT_NAME_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,15}")
"""A project name: 1 to 16 lowercase letters, digits or `_`, starting with a letter."""


SEMVER_PATTERN = re.compile(
    r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?"
)
"""A Semantic Versioning 2.0.0 string (https://semver.org/)."""


def validate_namespace_project_name(
    namespace: str, project_name: str, is_addon: bool = False
) -> None:
    """Validates the namespace and project name against `NAMESPACE_PATTERN` and
    `PROJECT_NAME_PATTERN`. An addon's namespace must also end with `_` and the project
    name's initials, `stark_mp` for `my_project`.

    Args:
        namespace (str): The namespace to validate.
        project_name (str): The project name to validate.
        is_addon (bool, optional): Whether this is for an addon. Defaults to False.

    Raises:
        ValueError: If validation fails for any requirement.
    """
    if not NAMESPACE_PATTERN.fullmatch(namespace):
        raise ValueError(
            f"Invalid namespace '{namespace}'. A namespace is 1 to 8 lowercase letters, digits "
            "or '_', starts with a letter, and cannot be 'minecraft'."
        )

    if not PROJECT_NAME_PATTERN.fullmatch(project_name):
        raise ValueError(
            f"Invalid project name '{project_name}'. A project name is 1 to 16 lowercase "
            "letters, digits or '_', and starts with a letter."
        )

    initials = _initials(project_name).lower()
    if is_addon and not re.fullmatch(rf"[a-z0-9_]+_{initials}", namespace):
        raise ValueError(
            f"Invalid namespace '{namespace}'. An addon's namespace must end with the project "
            f"name's initials, for example '{namespace.split('_')[0]}_{initials}'."
        )


def _option(
    section: ConfigSection,
    name: ConfigOption,
    default: Any = MISSING,
    *,
    factory: Any = MISSING,
    script: bool = False,
) -> Any:
    """A setting read from the `name` option of the `section` section of `anvilconfig.json`.

    Args:
        section (ConfigSection): The section the option is in.
        name (ConfigOption): The option.
        default (Any, optional): The value when the option is missing. Without a default or
            a factory, the option is required.
        factory (Callable, optional): Makes the value when the option is missing.
        script (bool, optional): The option is only written to the file for projects that
            use the Script API.
    """
    return field(
        default=default,
        default_factory=factory,
        metadata={"section": section, "name": name, "script": script},
    )


def _new_uuid() -> str:
    return str(uuid.uuid4())


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@dataclass(kw_only=True)
class AnvilConfig:
    """The settings of an Anvil project, read from its `anvilconfig.json`.

    It only holds values: building one never prompts, prints, writes a file or uses the
    network. `load_project` does that work for the project in the current folder.

    `CONFIG` is the shared instance. It loads the project in the current folder the
    first time one of its settings is read.
    """

    NAMESPACE: str = _option(ConfigSection.PACKAGE, ConfigOption.NAMESPACE)
    PROJECT_NAME: str = _option(ConfigSection.PACKAGE, ConfigOption.PROJECT_NAME)
    COMPANY: str = _option(ConfigSection.PACKAGE, ConfigOption.COMPANY)
    DISPLAY_NAME: str = _option(ConfigSection.PACKAGE, ConfigOption.DISPLAY_NAME)
    PROJECT_DESCRIPTION: str = _option(
        ConfigSection.PACKAGE, ConfigOption.PROJECT_DESCRIPTION
    )
    BEHAVIOUR_DESCRIPTION: str = _option(
        ConfigSection.PACKAGE, ConfigOption.BEHAVIOUR_DESCRIPTION
    )
    RESOURCE_DESCRIPTION: str = _option(
        ConfigSection.PACKAGE, ConfigOption.RESOURCE_DESCRIPTION
    )
    _TARGET: str = _option(ConfigSection.PACKAGE, ConfigOption.TARGET, "world")

    _RELEASE: str = _option(ConfigSection.MANIFEST, ConfigOption.RELEASE, "0.1.0")
    _RP_UUID: list[str] = _option(
        ConfigSection.MANIFEST, ConfigOption.RP_UUID, factory=lambda: [_new_uuid()]
    )
    _BP_UUID: list[str] = _option(
        ConfigSection.MANIFEST, ConfigOption.BP_UUID, factory=lambda: [_new_uuid()]
    )
    _PACK_UUID: str = _option(
        ConfigSection.MANIFEST, ConfigOption.PACK_UUID, factory=_new_uuid
    )
    _DATA_MODULE_UUID: str = _option(
        ConfigSection.MANIFEST, ConfigOption.DATA_MODULE_UUID, factory=_new_uuid
    )
    _RESOURCE_MODULE_UUID: str = _option(
        ConfigSection.MANIFEST, ConfigOption.RESOURCE_MODULE_UUID, factory=_new_uuid
    )
    _SCRIPT_MODULE_UUID: str = _option(
        ConfigSection.MANIFEST,
        ConfigOption.SCRIPT_MODULE_UUID,
        factory=_new_uuid,
        script=True,
    )

    _SCRIPT_API: bool = _option(ConfigSection.FEATURES, ConfigOption.SCRIPT_API, False)
    _SCRIPT_UI: bool = _option(ConfigSection.FEATURES, ConfigOption.SCRIPT_UI, False)
    PBR: bool = _option(ConfigSection.FEATURES, ConfigOption.PBR, False)
    _RANDOM_SEED: bool = _option(
        ConfigSection.FEATURES, ConfigOption.RANDOM_SEED, False
    )
    _PREVIEW: bool = _option(ConfigSection.FEATURES, ConfigOption.PREVIEW, False)
    _EXPERIMENTAL: bool = _option(
        ConfigSection.FEATURES, ConfigOption.EXPERIMENTAL, False
    )

    _ENTRY_POINT: str = _option(
        ConfigSection.BUILD, ConfigOption.ENTRY_POINT, "scripts/python/main.py"
    )
    _SCRIPT_BUNDLE_SCRIPT: str = _option(
        ConfigSection.BUILD,
        ConfigOption.JS_BUNDLE_SCRIPT,
        "node esbuild.js",
        script=True,
    )
    _MINIFY: bool = _option(ConfigSection.BUILD, ConfigOption.MINIFY, False)
    _BRARCHIVE: bool = _option(ConfigSection.BUILD, ConfigOption.BRARCHIVE, False)
    _ADD_STAMP: bool = _option(ConfigSection.BUILD, ConfigOption.ADD_STAMP, True)
    _STRICT_RULES: bool = _option(ConfigSection.BUILD, ConfigOption.STRICT_RULES, True)
    _EXPORT_TARGET: str = _option(
        ConfigSection.BUILD,
        ConfigOption.EXPORT_TARGET,
        factory=lambda: (
            ConfigExportTarget.LOCAL.value
            if sys.platform != "win32"
            else ConfigExportTarget.RELEASE.value
        ),
    )
    _MCADDON: bool = _option(ConfigSection.BUILD, ConfigOption.MCADDON, False)
    _MCWORLD: bool = _option(ConfigSection.BUILD, ConfigOption.MCWORLD, False)
    _ZIP: bool = _option(ConfigSection.BUILD, ConfigOption.ZIP, False)
    _TECH_NOTES: bool = _option(ConfigSection.BUILD, ConfigOption.TECH_NOTES, False)
    _ADDON_TAG: bool = _option(ConfigSection.BUILD, ConfigOption.ADDON_TAG, False)
    _OVERLAY: bool = _option(ConfigSection.BUILD, ConfigOption.OVERLAY, False)

    _LAST_CHECK: str = _option(
        ConfigSection.ANVIL, ConfigOption.LAST_CHECK, factory=_now
    )
    _VANILLA_VERSION: str = _option(
        ConfigSection.ANVIL, ConfigOption.VANILLA_VERSION, MANIFEST_BUILD
    )
    _ANVIL_VERSION: str = _option(
        ConfigSection.ANVIL, ConfigOption.ANVIL_VERSION, __version__
    )

    Report: ReportCollector = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if not isinstance(self._RELEASE, str) or not SEMVER_PATTERN.fullmatch(
            self._RELEASE
        ):
            raise ValueError(
                f"Invalid release version '{self._RELEASE}', must be a valid SemVer 2.0.0 string. Read more at https://semver.org/"
            )
        if self._TARGET not in ConfigPackageTarget:
            raise ValueError(
                f"Invalid package target '{self._TARGET}'. Must be one of {list(ConfigPackageTarget)}."
            )
        self._EXPORT_TARGET = resolve_export_target(
            self._EXPORT_TARGET, warn=False
        ).value
        validate_namespace_project_name(
            self.NAMESPACE, self.PROJECT_NAME, self._TARGET == ConfigPackageTarget.ADDON
        )
        self.Report = ReportCollector()
        self.Report.add_headers()

    def __getattr__(self, name: str) -> Any:
        if self is not CONFIG or self.__dict__ or name.startswith("__"):
            raise AttributeError(
                f"'{type(self).__name__}' object has no attribute '{name}'"
            )
        use(load_project())
        return getattr(self, name)

    @classmethod
    def from_dict(cls, data: dict[str, dict[str, Any]]) -> "AnvilConfig":
        """Reads the settings of a project from the content of its `anvilconfig.json`.

        Args:
            data (dict): The `package`, `manifest`, `features`, `build` and `anvil` sections. Missing
                options other than the package ones get their default.

        Raises:
            ValueError: A package option is missing, the release is not X.X.X, or a target
                is unknown.
        """
        upgraded = copy.deepcopy(data)
        upgrade_config_data(upgraded)
        values = {}
        for option in fields(cls):
            if not option.metadata:
                continue
            section, name = option.metadata["section"], option.metadata["name"]
            if name in upgraded.get(section, {}):
                values[option.name] = upgraded[section][name]
            elif option.default is MISSING and option.default_factory is MISSING:
                raise ValueError(
                    f"Missing '{name}' in the '{section}' section of anvilconfig.json."
                )
        return cls(**values)

    @classmethod
    def from_file(cls, path: str | Path = "anvilconfig.json") -> "AnvilConfig":
        """Reads the settings of the project whose `anvilconfig.json` is at `path`.

        Args:
            path (str | Path, optional): The config file. Defaults to the one in the current
                folder.
        """
        return cls.from_dict(orjson.loads(Path(path).read_bytes()))

    @property
    def _DEBUG(self) -> bool:
        """If the build was started with `--debug`."""
        return "--debug" in sys.argv

    @property
    def _PASCAL_PROJECT_NAME(self) -> str:
        """The initials of the project name, `sugar_rush` as `SR`."""
        return _initials(self.PROJECT_NAME)

    @property
    def _COM_MOJANG(self) -> Path:
        """The `com.mojang` folder the packs are exported to."""
        return com_mojang_path(resolve_export_target(self._EXPORT_TARGET, warn=False))

    @property
    def RP_PATH(self) -> Path:
        """The development resource pack folder."""
        return (
            self._COM_MOJANG / "development_resource_packs" / f"RP_{self.PROJECT_NAME}"
        )

    @property
    def BP_PATH(self) -> Path:
        """The development behavior pack folder."""
        return (
            self._COM_MOJANG / "development_behavior_packs" / f"BP_{self.PROJECT_NAME}"
        )

    @property
    def _WORLD_PATH(self) -> Path:
        """The development world folder."""
        return self._COM_MOJANG / "minecraftWorlds" / self.PROJECT_NAME


CONFIG: AnvilConfig = object.__new__(AnvilConfig)


def resolve_export_target(target: str, *, warn: bool = False) -> ConfigExportTarget:
    """Validates `target` as a `ConfigExportTarget` and falls back to `local` on non-Windows.

    Args:
        target (str): One of `release`, `preview`, or `local`.
        warn (bool, optional): Emit a warning when falling back to `local` on non-Windows.
            Defaults to False so pure config construction has no console side effects.

    Raises:
        ValueError: When `target` is not one of the three allowed export targets.
    """
    if target not in ConfigExportTarget:
        allowed = [member.value for member in ConfigExportTarget]
        raise ValueError(f"Invalid export target '{target}'. Must be one of {allowed}.")
    resolved = ConfigExportTarget(target)
    if sys.platform != "win32" and resolved != ConfigExportTarget.LOCAL:
        if warn:
            click.echo(
                click.style(
                    f"[WARNING]: export_target '{resolved.value}' is only supported on Windows; "
                    "falling back to 'local'.",
                    fg="yellow",
                )
            )
        return ConfigExportTarget.LOCAL
    return resolved


def com_mojang_path(target: ConfigExportTarget) -> Path:
    """The `com.mojang` folder for `target`."""
    if target == ConfigExportTarget.LOCAL:
        return Path.cwd() / "output" / "com.mojang"
    if target == ConfigExportTarget.PREVIEW:
        return PREVIEW_COM_MOJANG
    return RELEASE_COM_MOJANG


def upgrade_config_data(data: dict[str, dict[str, Any]]) -> bool:
    """Upgrades legacy `anvilconfig.json` entries in place and deletes obsolete Anvil options.

    - Moves `build.preview` to `features.preview`.
    - Replaces `build.local_export` with `build.export_target` (`release`, `preview`, or `local`).
    - Removes unknown keys from Anvil's managed sections (`package`, `manifest`, `features`,
      `build`, `anvil`) while leaving custom sections untouched.

    Returns:
        bool: True if `data` was modified.
    """
    changed = False
    build = data.get(ConfigSection.BUILD)
    if isinstance(build, dict):
        if ConfigOption.PREVIEW in build:
            features = data.setdefault(ConfigSection.FEATURES, {})
            if ConfigOption.PREVIEW not in features:
                features[ConfigOption.PREVIEW] = bool(build[ConfigOption.PREVIEW])
            del build[ConfigOption.PREVIEW]
            changed = True
        if "local_export" in build:
            if ConfigOption.EXPORT_TARGET not in build:
                local_export = bool(build["local_export"])
                preview = bool(
                    data.get(ConfigSection.FEATURES, {}).get(
                        ConfigOption.PREVIEW, False
                    )
                )
                if local_export:
                    target = ConfigExportTarget.LOCAL.value
                elif preview:
                    target = ConfigExportTarget.PREVIEW.value
                else:
                    target = ConfigExportTarget.RELEASE.value
                build[ConfigOption.EXPORT_TARGET] = target
            del build["local_export"]
            changed = True

    valid_by_section: dict[str, set[str]] = {
        section.value: set() for section in ConfigSection
    }
    for option in fields(AnvilConfig):
        if option.metadata:
            valid_by_section[option.metadata["section"].value].add(
                option.metadata["name"].value
            )
    for section_name, valid_keys in valid_by_section.items():
        section_data = data.get(section_name)
        if not isinstance(section_data, dict):
            continue
        obsolete = [key for key in section_data if key not in valid_keys]
        for key in obsolete:
            del section_data[key]
            changed = True

    return changed


class PreviewError(ValueError):
    """A feature of Minecraft Preview releases used without `features.preview`."""


class ExperimentalError(ValueError):
    """An experimental feature used without `features.experimental`."""


BetaError = ExperimentalError


def require_preview(feature: str) -> None:
    """Refuses a feature of Minecraft Preview releases unless `features.preview` is on.
    Prefer the `@preview` decorator or `json_field(..., preview=True)` of `anvil.lib.jsonmodel`.

    Args:
        feature (str): What is used, for the error: a class name, `Class.field`, or `Class.method`.

    Raises:
        PreviewError: When `features.preview` is off.
    """
    if not CONFIG._PREVIEW:
        raise PreviewError(
            f"{feature} requires Minecraft Preview: turn on features.preview in anvilconfig.json."
        )


def require_experimental(feature: str) -> None:
    """Refuses an experimental feature unless `features.experimental` is on.
    Prefer the `@experimental` decorator or `json_field(..., experimental=True)` of
    `anvil.lib.jsonmodel`.

    Args:
        feature (str): What is used, for the error: a class name, `Class.field`, or `Class.method`.

    Raises:
        ExperimentalError: When `features.experimental` is off.
    """
    if not CONFIG._EXPERIMENTAL:
        raise ExperimentalError(
            f"{feature} is experimental: turn on features.experimental in anvilconfig.json."
        )


def load_project() -> AnvilConfig:
    """Loads the project in the current folder.

    Upgrades legacy options and prunes obsolete keys in `anvilconfig.json`, asks for missing
    package options, writes defaults of other missing options, shows the project banner,
    checks for new versions once a day and, when run with `--clean`, deletes the development
    packs.

    Returns:
        AnvilConfig: The project's settings.
    """
    file = Config()
    if upgrade_config_data(file._config):
        file.save()
    options = [option for option in fields(AnvilConfig) if option.metadata]
    for option in options:
        section, name = option.metadata["section"], option.metadata["name"]
        if option.default is MISSING and option.default_factory is MISSING:
            if name not in file._config.get(section, {}):
                file.add_option(section, name, input(f"Missing '{name}': "))

    raw_export_target = file.get_option(
        ConfigSection.BUILD, ConfigOption.EXPORT_TARGET, default=None
    )
    if raw_export_target is not None:
        resolve_export_target(raw_export_target, warn=True)

    config = AnvilConfig.from_dict(file._config)
    for option in options:
        section, name = option.metadata["section"], option.metadata["name"]
        if option.metadata["script"] and not config._SCRIPT_API:
            continue
        if name not in file._config.get(section, {}):
            file.add_option(section, name, getattr(config, option.name))

    if "--no-brarchive" in sys.argv:
        config._BRARCHIVE = False
    elif config._BRARCHIVE or "--brarchive" in sys.argv:
        config._BRARCHIVE = True
        config._MINIFY = True
        config._ADD_STAMP = False

    AnvilDisplay.copyright()
    AnvilDisplay.project_display(config.DISPLAY_NAME, config._TARGET, config._PREVIEW)
    if config._SCRIPT_API:
        AnvilValidator.check_script_versions(config._PREVIEW, config._EXPERIMENTAL)
    file.add_option(ConfigSection.ANVIL, ConfigOption.ANVIL_VERSION, __version__)

    if datetime.now() - datetime.strptime(
        config._LAST_CHECK, "%Y-%m-%d %H:%M:%S"
    ) > timedelta(hours=24):
        vanilla_latest_build, latest_build = AnvilValidator.check_new_versions(
            config._PREVIEW, config._EXPERIMENTAL
        )
        file.add_option(
            ConfigSection.ANVIL, ConfigOption.VANILLA_VERSION, vanilla_latest_build
        )
        file.add_option(ConfigSection.ANVIL, ConfigOption.LAST_CHECK, _now())

    if "--clean" in sys.argv:
        from anvil.api.core.core import clean_old_dev

        clean_old_dev(config)

    return config


def use(config: AnvilConfig | None) -> None:
    """Makes `CONFIG` hold the settings of `config`.

    Args:
        config (AnvilConfig | None): The settings. None empties `CONFIG`, so it loads the
            project in the current folder on the next read.
    """
    CONFIG.__dict__.clear()
    if config is not None:
        CONFIG.__dict__.update(config.__dict__)


@contextmanager
def override(config: AnvilConfig | None = None, **values: Any) -> Iterator[AnvilConfig]:
    """Changes the settings in `CONFIG` for the length of a `with` block.

    Args:
        config (AnvilConfig, optional): The settings to use. Defaults to the current ones.
        **values: Settings to change, by attribute name, such as `PBR=True`.

    Yields:
        AnvilConfig: `CONFIG`.
    """
    previous = copy.copy(CONFIG)
    use(replace(config if config is not None else CONFIG, **values))
    try:
        yield CONFIG
    finally:
        use(previous)
