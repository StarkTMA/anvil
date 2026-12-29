"""A collection of useful functions and classes used throughout the program."""

import os
import shlex
import shutil
import subprocess
import sys
import zipfile
from collections.abc import Callable, Collection, Sequence
from datetime import datetime
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Any

import click
import orjson
import requests

from anvil.lib.format_versions import (
    MANIFEST_BUILD,
    MODULE_MINECRAFT_VANILLA_DATA_PREVIEW,
    script_module_versions,
)

from ..__version__ import __version__

if TYPE_CHECKING:
    from anvil.lib.jsonmodel.types import Color


USERPROFILE: Path = Path(os.getenv("USERPROFILE", Path.home()))
APPDATA: Path = Path(os.getenv("APPDATA", USERPROFILE / "AppData" / "Roaming"))

RELEASE_COM_MOJANG: Path = (
    APPDATA / "Minecraft Bedrock" / "Users" / "Shared" / "games" / "com.mojang"
)
PREVIEW_COM_MOJANG: Path = (
    APPDATA / "Minecraft Bedrock Preview" / "Users" / "Shared" / "games" / "com.mojang"
)

DESKTOP: Path = USERPROFILE / "Desktop"
OUTPUT = Path("output")
"""The project's output folder, for packages and local exports."""
IMAGE_EXTENSIONS_PRIORITY = [".tga", ".png", ".jpg", ".jpeg"]
SCRIPT_API_DEV_PACKAGES: tuple[str, ...] = (
    "@minecraft/server",
    "@minecraft/server-ui",
    "@minecraft/vanilla-data",
    "esbuild",
    "typescript",
)
SCRIPT_API_PACKAGES: tuple[str, ...] = (
    "@minecraft/server",
    "@minecraft/server-ui",
    "@minecraft/vanilla-data",
    "@starktma/minecraft-utils",
    "esbuild",
    "typescript",
)


class Directory:
    @classmethod
    def create(cls, path: str | Path):
        """
        Creates a new directory, with its missing parents.

        Args:
            path (str | Path): The path to the new directory. A relative path is relative to
                the current folder.
        """
        Path(path).mkdir(parents=True, exist_ok=True)

    @classmethod
    def copy_files(
        cls,
        old_dir: str | Path,
        new_dir: str | Path,
        target_file: str,
        rename: str | None = None,
    ):
        """
        Copies a file from one directory to another.

        Args:
            old_dir (str | Path): The path to the source directory.
            new_dir (str | Path): The path to the destination directory.
            target_file (str): The name of the file to be copied.
            rename (str | None, optional): The new name for the copied file. Defaults to None.
        """
        from anvil.lib.brarchive import BrArchivePacker

        source = Path(old_dir) / target_file
        target = Path(new_dir) / (rename or target_file)
        if BrArchivePacker.captures(target):
            BrArchivePacker.capture(target, source.read_bytes())
            return
        cls.create(new_dir)
        shutil.copyfile(source, target)

    @classmethod
    def copy_folder(cls, old_dir: str | Path, new_dir: str | Path):
        """
        Copies a folder and all its contents to a new location.

        Args:
            old_dir (str | Path): The path to the source directory.
            new_dir (str | Path): The path to the destination directory.
        """
        cls.create(new_dir)
        shutil.copytree(
            Path(old_dir).resolve(), Path(new_dir).resolve(), dirs_exist_ok=True
        )

    @classmethod
    def move_folder(cls, old_dir: str | Path, new_dir: str | Path) -> None:
        """
        Moves a folder and all its contents to a new location.

        Args:
            old_dir (str | Path): The path to the source directory.
            new_dir (str | Path): The path to the destination directory.
        """
        cls.create(new_dir)
        shutil.move(Path(old_dir).resolve(), Path(new_dir).resolve())


class AnvilIO:
    _FILE_TYPE_COMMENT = {
        "json": "//",
        "material": "//",
        "py": "#",
        "mcfunction": "#",
        "lang": "##",
    }
    _STAMP_EXCLUDE_FILES = frozenset(
        {
            "package.json",
            "tsconfig.json",
            "esbuild.js",
            "launch.json",
            ".gitignore",
            ".editorconfig",
        }
    )
    _STAMP_EXCLUDE_EXTENSIONS = frozenset(
        {
            "yml",
            "code-workspace",
        }
    )
    _IDENTIFIER_NAMES = frozenset(
        {
            "Biome",
            "Block",
            "Item",
            "Entity",
        }
    )

    @staticmethod
    def _should_keep_shortened_value(key: str, value) -> bool:
        if ":" in key:
            return True
        if key.startswith(("#", "$")) and value == "":
            return True
        return value not in ({}, [], None, "None", "")

    @classmethod
    def _normalize_json_like(cls, value: Any) -> Any:
        if value is None or isinstance(value, (bool, int, float)):
            return value

        if isinstance(value, dict):
            shortened = {}

            from anvil.lib.jsonmodel.jsontypes import KeptObject

            for key, item in value.items():
                key_str = str(key)
                shortened_value = cls._normalize_json_like(item)
                if isinstance(item, KeptObject) or cls._should_keep_shortened_value(
                    key_str, shortened_value
                ):
                    shortened[key_str] = shortened_value

            return shortened

        if isinstance(value, list):
            shortened = []

            for item in value:
                shortened_value = cls._normalize_json_like(item)
                if shortened_value != []:
                    shortened.append(shortened_value)

            return shortened

        if isinstance(value, tuple):
            return [cls._normalize_json_like(item) for item in value]

        if isinstance(value, StrEnum):
            return value.value

        if isinstance(value, str):
            return value.replace("\\", "/")

        from anvil.api.core.filters import Filter

        if isinstance(value, Filter):
            return cls._normalize_json_like(value.__export_dict__())

        from anvil.lib.jsonmodel import JsonComponent, JsonObject

        if isinstance(value, JsonObject):
            return cls._normalize_json_like(value.__json__())

        if isinstance(value, type) and issubclass(value, JsonComponent):
            return cls._normalize_json_like(value.identifier)

        class_name = value.__class__.__name__

        if class_name in cls._IDENTIFIER_NAMES:
            return cls._normalize_json_like(value.identifier)

        if class_name == "LootTable":
            return cls._normalize_json_like(value.table_path)

        return value

    @classmethod
    def _dump_json_like(cls, content, minify: bool = False) -> bytes:
        option = 0 if minify else orjson.OPT_INDENT_2
        normalized = cls._normalize_json_like(content)
        return orjson.dumps(normalized, option=option)

    @classmethod
    def _get_file_stamp(cls, name: str, type: str, company: str, minify: bool) -> str:
        prefix = cls._FILE_TYPE_COMMENT.get(type, "//")
        time = datetime.now(datetime.now().astimezone().tzinfo).strftime(
            "%d-%m-%Y %H:%M:%S %z"
        )

        stamp = [
            f"Filename: {name}",
            f"Generated with StarkTMA/Anvil {__version__}",
            f"Time: {time}",
            f"Property of {company}",
        ]

        if minify:
            return "".join(prefix + line for line in stamp) + "\n"
        else:
            return "\n".join(prefix + line for line in stamp) + "\n\n"

    @classmethod
    def _parse_json_like(
        cls, content: str | bytes | dict | list, minify: bool = False
    ) -> bytes:
        return cls._dump_json_like(content, minify=minify)

    @classmethod
    def _should_stamp(cls, name: str, file_type: str, stamp: bool) -> bool:
        if not stamp:
            return False
        if Path(name).name.lower() in cls._STAMP_EXCLUDE_FILES:
            return False
        if file_type.lower() in cls._STAMP_EXCLUDE_EXTENSIONS:
            return False
        return True

    @classmethod
    def file(
        cls,
        name: str,
        content: str | bytes | dict | list,
        directory: str | Path,
        mode: str,
        *,
        stamp: bool = True,
    ):
        """
        Create or modify a file with the given content.

        Args:
            name (str): The name of the file.
            content (Any): The content of the file.
            directory (str | Path): The folder where the file is created or modified.
            mode (str): The file mode, either "w" (write) or "a" (append).
            stamp (bool, optional): Whether to prepend the Anvil metadata comment
                when `add_stamp` is enabled. Configuration files are never stamped.
                Defaults to True.

        Note:
            The file content is converted to the appropriate format based on the file extension.
        """

        from anvil.lib.config import CONFIG

        path = Path(directory) / name
        type = name.split(".")[-1]

        if type in ["json", "material", "code-workspace"]:
            content = cls._parse_json_like(
                content, minify=CONFIG._MINIFY or "--minify" in sys.argv
            )

        if CONFIG._ADD_STAMP and cls._should_stamp(name, type, stamp):
            file_stamp = cls._get_file_stamp(
                name,
                type,
                CONFIG.COMPANY,
                minify=CONFIG._MINIFY or "--minify" in sys.argv,
            )

            if isinstance(content, bytes):
                content = file_stamp.encode("utf-8") + content
            else:
                content = file_stamp + str(content)

        from anvil.lib.brarchive import BrArchivePacker

        data = content if isinstance(content, bytes) else str(content).encode("utf-8")
        if BrArchivePacker.capture(path, data, append="a" in mode):
            return

        Directory.create(directory)
        if isinstance(content, bytes):
            binary_mode = mode if "b" in mode else f"{mode}b"
            with path.open(binary_mode) as file:
                file.write(content)
            return

        with path.open(mode, encoding="utf-8") as file:
            file.write(content)


class AnvilArchive:
    _EXCLUDED_EXTENSIONS = {".js.map"}
    _STORED_EXTENSIONS = {}
    _FAST_COMPRESS_LEVEL = 3

    @classmethod
    def write_entry(
        cls, ziph: zipfile.ZipFile, file_path: Path, archive_path: PurePosixPath
    ) -> None:
        file_name = file_path.name.lower()
        if any(file_name.endswith(ext) for ext in cls._EXCLUDED_EXTENSIONS):
            return

        if file_path.suffix.lower() in cls._STORED_EXTENSIONS:
            ziph.write(
                file_path, archive_path.as_posix(), compress_type=zipfile.ZIP_STORED
            )
            return

        ziph.write(
            file_path,
            archive_path.as_posix(),
            compress_type=zipfile.ZIP_DEFLATED,
            compresslevel=cls._FAST_COMPRESS_LEVEL,
        )

    @classmethod
    def from_mapping(
        cls,
        zip_name: Path,
        dir_list: dict[Path, PurePosixPath],
        entries: dict[PurePosixPath, bytes | tuple[Path, str]] | None = None,
        exclude_dirs: frozenset[str] = frozenset(),
    ) -> None:
        """
        Create a ZIP archive containing multiple directories and files.

        The archive is written next to `zip_name` under a temporary name and only takes
        its final name once complete, so a failed packaging never leaves a partial
        archive behind.

        Args:
            zip_name (Path): The ZIP archive to write.
            dir_list (dict[Path, PurePosixPath]): The folders and files to add, each mapped to
                the folder it goes in inside the archive.
            entries (dict[PurePosixPath, bytes | tuple[Path, str]], optional): Files that
                are not on disk, by their path inside the archive: content held in memory,
                or an `(archive, member)` pair copied straight out of another ZIP archive.
            exclude_dirs (frozenset[str], optional): Names of folders left out, with
                their content, wherever they are in the added folders.

        Note:
            The target directories represent the structure inside the ZIP archive.
        """
        zip_name = Path(zip_name)
        partial = zip_name.with_name(f"{zip_name.name}.part")
        try:
            with zipfile.ZipFile(
                partial,
                "w",
                compression=zipfile.ZIP_DEFLATED,
                compresslevel=cls._FAST_COMPRESS_LEVEL,
            ) as zipf:
                for source, target in dir_list.items():
                    if source.is_dir():
                        source_root = source.resolve()
                        for root, dirs, files in source_root.walk():
                            dirs[:] = [d for d in dirs if d not in exclude_dirs]
                            for file_name in files:
                                file_path = root / file_name
                                relative_path = file_path.relative_to(source_root)
                                archive_path = target / relative_path.as_posix()
                                cls.write_entry(zipf, file_path, archive_path)
                    else:
                        cls.write_entry(zipf, source, target / source.name)

                sources: dict[Path, zipfile.ZipFile] = {}
                try:
                    for archive_path, data in (entries or {}).items():
                        if isinstance(data, bytes):
                            zipf.writestr(
                                archive_path.as_posix(),
                                data,
                                compress_type=zipfile.ZIP_DEFLATED,
                                compresslevel=cls._FAST_COMPRESS_LEVEL,
                            )
                            continue
                        archive, member = data
                        if archive not in sources:
                            sources[archive] = zipfile.ZipFile(archive)
                        with (
                            sources[archive].open(member) as src,
                            zipf.open(
                                archive_path.as_posix(), "w", force_zip64=True
                            ) as dst,
                        ):
                            shutil.copyfileobj(src, dst)
                finally:
                    for source_zip in sources.values():
                        source_zip.close()
            partial.replace(zip_name)
        except BaseException:
            partial.unlink(missing_ok=True)
            raise

    @classmethod
    def marketplace_zip(cls, art: dict[PurePosixPath, bytes] | None = None):
        """Packages the project into the Marketplace `.zip`.

        Args:
            art (dict[PurePosixPath, bytes], optional): The store and marketing art, by
                their path inside the archive, held in memory and written straight into it.
        """
        from anvil.lib.config import CONFIG, ConfigPackageTarget

        Directory.create(OUTPUT)

        content_structure: dict[Path, PurePosixPath] = {}

        if CONFIG._TARGET == ConfigPackageTarget.ADDON:
            ZIP_RP_PATH = PurePosixPath(
                "Content", "resource_packs", f"RP_{CONFIG._PASCAL_PROJECT_NAME}"
            )
            ZIP_BP_PATH = PurePosixPath(
                "Content", "behavior_packs", f"BP_{CONFIG._PASCAL_PROJECT_NAME}"
            )
            content_structure.update(
                {
                    CONFIG.RP_PATH: ZIP_RP_PATH,
                    CONFIG.BP_PATH: ZIP_BP_PATH,
                }
            )

        else:
            world_root = PurePosixPath("Content", "world_template")
            content_structure.update(
                {
                    CONFIG.RP_PATH: world_root
                    / "resource_packs"
                    / f"RP_{CONFIG._PASCAL_PROJECT_NAME}",
                    CONFIG.BP_PATH: world_root
                    / "behavior_packs"
                    / f"BP_{CONFIG._PASCAL_PROJECT_NAME}",
                }
            )
            world_files, world_entries = cls.world_content(
                world_root, include_db=not CONFIG._RANDOM_SEED
            )
            content_structure.update(world_files)
            art = {**world_entries, **(art or {})}

        # The Marketplace zip only ever holds loose packs.
        AnvilArchive.from_mapping(
            OUTPUT / f"{CONFIG.PROJECT_NAME}.zip",
            content_structure,
            art,
            exclude_dirs=frozenset({"__brarchive"}),
        )

    _WORLD_GENERATED = (
        "manifest.json",
        "world_behavior_packs.json",
        "world_resource_packs.json",
    )
    """World files Anvil writes on every build."""

    _WORLD_DATA = ("level.dat", "levelname.txt")
    """World files that come from a real world, with its `db/` folder."""

    preset_name: str | None = None
    """The world preset chosen with `compile(extract_world=...)`. Defaults to the
    project name."""

    @classmethod
    def world_preset(cls) -> Path | None:
        """The world preset of the project, `world/<name>.mcworld`, if there is one.

        The name is the one given to `compile(extract_world=...)`, or the project name.
        """
        from anvil.lib.config import CONFIG

        preset = Path("world") / f"{cls.preset_name or CONFIG.PROJECT_NAME}.mcworld"
        return preset if preset.is_file() else None

    @classmethod
    def world_content(
        cls, root: PurePosixPath, include_db: bool = True
    ) -> tuple[dict[Path, PurePosixPath], dict[PurePosixPath, tuple[Path, str]]]:
        """The files of the packaged world, other than its packs, placed under `root`.

        The manifest, the world pack lists, the texts and the world icon are the ones
        this build wrote to the development world. The world itself (`level.dat`,
        `levelname.txt` and `db/`) is copied straight out of the world preset
        (`world_preset`), so local and CI builds package the same world. A world in
        `com.mojang` is never packaged. The preset's world icon is used when the build
        made none.

        Args:
            root (PurePosixPath): The folder of the world inside the archive.
            include_db (bool, optional): Whether to include the `db/` folder.

        Returns:
            The files on disk, as for `from_mapping`, and the entries copied from the
            preset.

        Raises:
            FileNotFoundError: The project has no world preset.
            ValueError: The preset has no `level.dat`.
        """
        from anvil.lib.config import CONFIG

        world = CONFIG._WORLD_PATH
        files: dict[Path, PurePosixPath] = {world / "texts": root / "texts"}
        files.update({world / name: root for name in cls._WORLD_GENERATED})
        entries: dict[PurePosixPath, tuple[Path, str]] = {}

        preset = cls.world_preset()
        if preset is None:
            name = cls.preset_name or CONFIG.PROJECT_NAME
            raise FileNotFoundError(
                f"No world to package. Export the world from Minecraft to world/{name}.mcworld."
            )

        with zipfile.ZipFile(preset) as zf:
            members = [name for name in zf.namelist() if not name.endswith("/")]
        level = next(
            (name for name in members if PurePosixPath(name).name == "level.dat"),
            None,
        )
        if level is None or len(PurePosixPath(level).parts) > 2:
            raise ValueError(f"The world preset {preset} has no level.dat.")
        # Exported worlds sit at the archive root, some inside a single folder.
        prefix = PurePosixPath(level).parent.as_posix()
        prefix = "" if prefix == "." else f"{prefix}/"

        wanted = set(cls._WORLD_DATA)
        if not (world / "world_icon.jpeg").is_file():
            wanted.add("world_icon.jpeg")
        else:
            files[world / "world_icon.jpeg"] = root
        for name in members:
            if not name.startswith(prefix):
                continue
            rel = PurePosixPath(name[len(prefix) :])
            if rel.as_posix() in wanted or (include_db and rel.parts[0] == "db"):
                entries[root / rel] = (preset, name)
        return files, entries

    @classmethod
    def mcworld(cls):
        from anvil.api.core.core import CONFIG

        Directory.create(OUTPUT)

        content_structure = {
            CONFIG.RP_PATH: PurePosixPath(
                "resource_packs", f"RP_{CONFIG.PROJECT_NAME}"
            ),
            CONFIG.BP_PATH: PurePosixPath(
                "behavior_packs", f"BP_{CONFIG.PROJECT_NAME}"
            ),
        }
        world_files, world_entries = cls.world_content(PurePosixPath())
        content_structure.update(world_files)

        AnvilArchive.from_mapping(
            OUTPUT / f"{CONFIG.PROJECT_NAME}.mcworld",
            content_structure,
            world_entries,
        )

    @classmethod
    def mcaddon(cls) -> None:
        from anvil.api.core.core import CONFIG

        Directory.create(OUTPUT)

        content_structure = {
            CONFIG.RP_PATH: PurePosixPath(f"RP_{CONFIG.PROJECT_NAME}"),
            CONFIG.BP_PATH: PurePosixPath(f"BP_{CONFIG.PROJECT_NAME}"),
        }

        AnvilArchive.from_mapping(
            OUTPUT / f"{CONFIG.PROJECT_NAME}.mcaddon",
            content_structure,
        )

    @classmethod
    def extract(
        cls, archive: str | Path, destination: str | Path, *, clean: bool = False
    ) -> None:
        """Safely extracts a ZIP archive to `destination` after validating all entry paths."""
        dest_root = Path(destination).resolve()
        with zipfile.ZipFile(archive, "r") as zip_ref:
            infos = zip_ref.infolist()
            for info in infos:
                if (info.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError(
                        f"Unsafe archive entry (symlink): {info.filename!r}"
                    )
                member = info.filename.replace("\\", "/")
                if (
                    ":" in member
                    or PurePosixPath(member).is_absolute()
                    or Path(member).is_absolute()
                ):
                    raise ValueError(f"Unsafe archive entry path: {info.filename!r}")
                target = (dest_root / member).resolve()
                if target != dest_root and not target.is_relative_to(dest_root):
                    raise ValueError(f"Unsafe archive entry path: {info.filename!r}")

            if clean:
                shutil.rmtree(destination, ignore_errors=True)
                Directory.create(destination)

            for info in infos:
                member = info.filename.replace("\\", "/").lstrip("/")
                if not member:
                    continue
                target = (dest_root / member).resolve()
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with zip_ref.open(info, "r") as src, target.open("wb") as dst:
                        shutil.copyfileobj(src, dst)


class AnvilFormatter:
    @staticmethod
    def _normalize_min_max(
        value: Any,
        name: str = "value",
        *,
        value_types: tuple[type, ...] = (int, float),
        clamp_min: int | float | None = None,
        clamp_max: int | float | None = None,
    ) -> tuple[int | float, int | float]:
        if (
            not isinstance(value, (tuple, list))
            or len(value) != 2
            or not all(isinstance(item, value_types) for item in value)
        ):
            value_names = " or ".join(value_type.__name__ for value_type in value_types)
            raise ValueError(
                f"{name} must be a tuple or list of 2 {value_names} values"
            )

        minimum, maximum = value
        if minimum > maximum:
            minimum, maximum = maximum, minimum
        if clamp_min is not None:
            minimum = max(clamp_min, minimum)
            maximum = max(clamp_min, maximum)
        if clamp_max is not None:
            minimum = min(clamp_max, minimum)
            maximum = min(clamp_max, maximum)

        return minimum, maximum

    @classmethod
    def min_max_dict(
        cls,
        value: Any,
        name: str = "value",
        *,
        value_types: tuple[type, ...] = (int, float),
        clamp_min: int | float | None = None,
        clamp_max: int | float | None = None,
    ) -> dict[str, Any]:
        minimum, maximum = cls._normalize_min_max(
            value,
            name,
            value_types=value_types,
            clamp_min=clamp_min,
            clamp_max=clamp_max,
        )
        return {"min": minimum, "max": maximum}

    @classmethod
    def min_max_list(
        cls,
        value: Any,
        name: str = "value",
        *,
        value_types: tuple[type, ...] = (int, float),
        clamp_min: int | float | None = None,
        clamp_max: int | float | None = None,
    ) -> list[Any]:
        minimum, maximum = cls._normalize_min_max(
            value,
            name,
            value_types=value_types,
            clamp_min=clamp_min,
            clamp_max=clamp_max,
        )
        return [minimum, maximum]

    @classmethod
    def range_min_max_dict(
        cls,
        value: float | int | tuple[float | int, float | int],
        name: str = "value",
        *,
        value_types: tuple[type, ...] = (int, float),
        clamp_min: int | float | None = None,
        clamp_max: int | float | None = None,
    ) -> dict[str, Any]:
        if isinstance(value, (float, int)):
            value = (value, value)

        minimum, maximum = cls._normalize_min_max(
            value,
            name,
            value_types=value_types,
            clamp_min=clamp_min,
            clamp_max=clamp_max,
        )
        return {"range_min": minimum, "range_max": maximum}

    @classmethod
    def convert_color(
        cls,
        color: Color,
        target: Color | None = None,
    ) -> Color:
        """Converts a color from any supported format to the target format.

        Supported input formats:
        - Hex string: "#RRGGBB", "#RRGGBBAA", "#RGB", or "#RGBA" (short format)
        - RGB/RGBA (0-1): tuple of 3 or 4 floats in range [0, 1]
        - RGB255/RGBA255 (0-255): tuple of 3 or 4 ints in range [0, 255]

        Args:
            color (Color): The input color in any supported format.
            target: The target color type (RGB, RGBA, RGB255, RGBA255, HexRGB, or HexRGBA).
                    If None, returns normalized version of input format.

        Returns:
            Color: The color converted to the target format.

        Raises:
            ValueError: If the color format is invalid or cannot be determined.
            TypeError: If the color type is not supported.

        Examples:
            >>> convert_color("#FF0000", RGB)
            (1.0, 0.0, 0.0)
            >>> convert_color("#F00", RGB)
            (1.0, 0.0, 0.0)
            >>> convert_color("#F00")  # No target, normalizes to full hex
            "#ff0000"
            >>> convert_color((1.0, 0.0, 0.0), HexRGB)
            "#ff0000"
            >>> convert_color((1.0, 0.0, 0.0), HexRGBA)
            "#ff0000ff"
            >>> convert_color((255, 0, 0), RGB)
            (1.0, 0.0, 0.0)
            >>> convert_color((0.5, 0.5, 0.5), RGBA)
            (0.5, 0.5, 0.5, 1.0)
            >>> convert_color((128, 64, 32))  # No target, normalizes to RGB255
            (128.0, 64.0, 32.0)
        """
        from anvil.lib.jsonmodel.types import (
            RGB,
            RGB255,
            RGBA,
            RGBA255,
            HexRGB,
            HexRGBA,
        )

        if isinstance(color, str):
            if not color.startswith("#"):
                raise ValueError("Hex color must start with '#'")
            hex_color = color.lstrip("#")
            if len(hex_color) not in [3, 4, 6, 8]:
                raise ValueError(
                    "Hex color must be 3 (#RGB), 4 (#RGBA), 6 (#RRGGBB), or 8 (#RRGGBBAA) characters after '#'"
                )
            is_str = True
        elif isinstance(color, (tuple, list)):
            if len(color) not in [3, 4]:
                raise ValueError(
                    "Color tuple/list must have 3 (RGB) or 4 (RGBA) elements"
                )
            is_str = False
        else:
            raise TypeError(
                f"Unsupported color type: {type(color).__name__}. Expected str, tuple, or list."
            )

        convert_target = None
        if target is None:
            if is_str:
                convert_target = HexRGBA if len(hex_color) in [4, 8] else HexRGB
            else:
                max_val = float(max(color))
                has_alpha = len(color) == 4
                convert_target = (
                    RGBA255
                    if has_alpha and max_val > 1.0
                    else RGB255 if max_val > 1.0 else RGBA if has_alpha else RGB
                )
        else:
            convert_target = target

        if is_str:
            if len(hex_color) in [3, 4]:
                hex_color = "".join([c * 2 for c in hex_color])

            r = int(hex_color[0:2], 16) / 255.0
            g = int(hex_color[2:4], 16) / 255.0
            b = int(hex_color[4:6], 16) / 255.0
            a = int(hex_color[6:8], 16) / 255.0 if len(hex_color) == 8 else 1.0
        else:
            max_val = float(max(color))

            if max_val > 1.0:
                r = clamp(float(color[0]), 0.0, 255.0) / 255.0
                g = clamp(float(color[1]), 0.0, 255.0) / 255.0
                b = clamp(float(color[2]), 0.0, 255.0) / 255.0
                a = (
                    clamp(float(color[3]), 0.0, 255.0) / 255.0
                    if len(color) == 4
                    else 1.0
                )
            else:
                r = clamp(float(color[0]), 0.0, 1.0)
                g = clamp(float(color[1]), 0.0, 1.0)
                b = clamp(float(color[2]), 0.0, 1.0)
                a = clamp(float(color[3]), 0.0, 1.0) if len(color) == 4 else 1.0

        if convert_target in (HexRGB, HexRGBA):
            hex_r = int(round(r * 255))
            hex_g = int(round(g * 255))
            hex_b = int(round(b * 255))
            hex_a = int(round(a * 255))

            return (
                f"#{hex_r:02x}{hex_g:02x}{hex_b:02x}{hex_a:02x}"
                if convert_target is HexRGBA
                else f"#{hex_r:02x}{hex_g:02x}{hex_b:02x}"
            )

        elif convert_target is RGB:
            return (r, g, b)

        elif convert_target is RGBA:
            return (r, g, b, a)

        elif convert_target is RGB255:
            return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))

        elif convert_target is RGBA255:
            return (
                int(round(r * 255)),
                int(round(g * 255)),
                int(round(b * 255)),
                int(round(a * 255)),
            )

        else:
            raise ValueError(f"Unsupported target format: {convert_target}")


class AnvilValidator:
    @staticmethod
    def _version_key(version: str) -> tuple[int, int, int, int] | None:
        """Orders npm versions by major.minor.patch and release channel.

        An `-rc` sorts below the final release of the same number, while `-beta` and
        `-preview` sort above it because they carry APIs that release does not have.

        Returns:
            tuple[int, int, int, int] | None: The sort key, or None when `version` is not
                a `major.minor.patch` version.
        """
        core, _, prerelease = version.partition("-")
        parts = core.split(".")
        if len(parts) != 3 or not all(part.isdigit() for part in parts):
            return None
        if not prerelease:
            rank = 0
        elif prerelease.startswith("rc"):
            rank = -1
        else:
            rank = 1
        return int(parts[0]), int(parts[1]), int(parts[2]), rank

    @classmethod
    def supported_npm_versions(
        cls, preview: bool = False, experimental: bool = False
    ) -> dict[str, str]:
        """The newest version of each Script API npm package that Anvil targets.

        `@minecraft/server` and `@minecraft/server-ui` follow the 4-way `(preview, experimental)`
        track from `script_module_versions`. `@minecraft/vanilla-data` follows `preview`.

        Args:
            preview (bool, optional): The project builds for Minecraft Preview.
            experimental (bool, optional): The project uses experimental features.
        """
        server, server_ui = script_module_versions(preview, experimental)
        return {
            "@minecraft/server": server,
            "@minecraft/server-ui": server_ui,
            "@minecraft/vanilla-data": (
                MODULE_MINECRAFT_VANILLA_DATA_PREVIEW if preview else MANIFEST_BUILD
            ),
        }

    @classmethod
    def _capped_latest(
        cls, name: str, current: str, latest: str, supported: dict[str, str]
    ) -> str | None:
        """The latest version to report for an outdated npm package.

        Script API packages are capped at the version Anvil supports.

        Returns:
            str | None: The version to report, or None when the package should not be
                reported because it is already at the supported version or above it.
        """
        if name not in supported:
            return latest
        cap = cls._version_key(supported[name])
        latest_key = cls._version_key(latest)
        if cap is None or latest_key is None or latest_key <= cap:
            return latest
        current_key = cls._version_key(current)
        if current_key is not None and current_key >= cap:
            return None
        return supported[name]

    @classmethod
    def check_script_versions(
        cls, preview: bool = False, experimental: bool = False
    ) -> None:
        """Warns about installed Script API npm packages newer than what Anvil supports.

        The manifest still pins the module versions Anvil supports, so the game uses
        those. A newer package only exposes APIs that will not work in game.

        Args:
            preview (bool, optional): The project builds for Minecraft Preview.
            experimental (bool, optional): The project uses experimental features.
        """
        for name, supported in cls.supported_npm_versions(
            preview, experimental
        ).items():
            package_file = Path("node_modules", *name.split("/"), "package.json")
            try:
                installed = str(orjson.loads(package_file.read_bytes())["version"])
            except OSError, orjson.JSONDecodeError, KeyError, TypeError:
                continue
            installed_key = cls._version_key(installed)
            supported_key = cls._version_key(supported)
            if installed_key and supported_key and installed_key > supported_key:
                click.echo(
                    click.style(
                        f"[WARN]: {name} {installed} is newer than {supported}, the version "
                        "Anvil supports. APIs added after it will not work in game.",
                        fg="red",
                    )
                )

    @classmethod
    def check_new_versions(cls, preview: bool = False, experimental: bool = False):
        click.echo(click.style("Checking for package updates...", fg="cyan"))
        outdated_packages: list[dict[str, str]] = []
        supported = cls.supported_npm_versions(preview, experimental)

        npm = shutil.which("npm")
        if npm is not None:
            try:
                res = subprocess.run(
                    [npm, "outdated", "--json"],
                    capture_output=True,
                    text=True,
                )
                if res.stdout and res.stdout.strip():
                    try:
                        npm_data = orjson.loads(res.stdout)
                        for pkg_name, pkg_info in npm_data.items():
                            if isinstance(pkg_info, dict):
                                current = str(pkg_info.get("current", "N/A"))
                                latest = cls._capped_latest(
                                    pkg_name,
                                    current,
                                    str(
                                        pkg_info.get(
                                            "latest", pkg_info.get("wanted", "N/A")
                                        )
                                    ),
                                    supported,
                                )
                                if latest is None:
                                    continue
                                outdated_packages.append(
                                    {
                                        "name": pkg_name,
                                        "type": "npm",
                                        "current": current,
                                        "latest": latest,
                                    }
                                )
                    except orjson.JSONDecodeError:
                        for line in res.stdout.splitlines():
                            parts = line.split()
                            if len(parts) >= 4 and not line.startswith("Package"):
                                latest = cls._capped_latest(
                                    parts[0], parts[1], parts[3], supported
                                )
                                if latest is None:
                                    continue
                                outdated_packages.append(
                                    {
                                        "name": parts[0],
                                        "type": "npm",
                                        "current": parts[1],
                                        "latest": latest,
                                    }
                                )
            except OSError, subprocess.SubprocessError:
                pass

        try:
            res = subprocess.run(
                [sys.executable, "-m", "pip", "list", "--outdated", "--format=json"],
                capture_output=True,
                text=True,
            )
            if res.stdout and res.stdout.strip():
                try:
                    pip_data = orjson.loads(res.stdout)
                    for pkg in pip_data:
                        if (
                            isinstance(pkg, dict)
                            and "mcanvil" in pkg.get("name", "").lower()
                        ):
                            outdated_packages.append(
                                {
                                    "name": pkg.get("name", "mcanvil"),
                                    "type": "pip",
                                    "current": str(pkg.get("version", "N/A")),
                                    "latest": str(pkg.get("latest_version", "N/A")),
                                }
                            )
                except orjson.JSONDecodeError:
                    for line in res.stdout.splitlines():
                        if "mcanvil" in line.lower():
                            parts = line.split()
                            if len(parts) >= 3:
                                outdated_packages.append(
                                    {
                                        "name": parts[0],
                                        "type": "pip",
                                        "current": parts[1],
                                        "latest": parts[2],
                                    }
                                )
        except OSError, subprocess.SubprocessError:
            pass

        if outdated_packages:
            pkg_w = max(len("Package"), max(len(p["name"]) for p in outdated_packages))
            type_w = max(len("Type"), max(len(p["type"]) for p in outdated_packages))
            curr_w = max(
                len("Current"), max(len(p["current"]) for p in outdated_packages)
            )
            late_w = max(
                len("Latest"), max(len(p["latest"]) for p in outdated_packages)
            )

            header = f"{'Package':<{pkg_w}}  {'Type':<{type_w}}  {'Current':<{curr_w}}  {'Latest':<{late_w}}"
            separator = f"{'-' * pkg_w}  {'-' * type_w}  {'-' * curr_w}  {'-' * late_w}"
            click.echo(click.style(header, fg="yellow", bold=True))
            click.echo(click.style(separator, fg="bright_black"))

            for p in outdated_packages:
                name_str = click.style(f"{p['name']:<{pkg_w}}", fg="cyan")
                type_str = click.style(f"{p['type']:<{type_w}}", fg="magenta")
                curr_str = click.style(f"{p['current']:<{curr_w}}", fg="red")
                late_str = click.style(f"{p['latest']:<{late_w}}", fg="green")
                click.echo(f"{name_str}  {type_str}  {curr_str}  {late_str}")
        else:
            click.echo(click.style("[INFO]: All packages are up to date.", fg="green"))

        try:
            request = requests.get(
                "https://raw.githubusercontent.com/Mojang/bedrock-samples/refs/heads/main/version.json"
            )
            vanilla_latest_build: str = orjson.loads(request.text)["latest"]["version"]
        except requests.RequestException, orjson.JSONDecodeError, KeyError, TypeError:
            click.echo(
                click.style(
                    "[WARN]: Could not fetch latest Minecraft version.", fg="yellow"
                )
            )
            vanilla_latest_build = MANIFEST_BUILD

        return vanilla_latest_build, __version__

    @classmethod
    def is_color_value(cls, value) -> bool:
        """
        Check if a value is a color value (not a texture file name).
        Returns True for RGB/RGBA tuples and hex color strings.
        Returns False for texture file names (plain strings without # prefix).
        """
        if value is None:
            return False

        if (
            isinstance(value, (tuple, list))
            and len(value) in (3, 4)
            and any(
                [
                    all(isinstance(c, int) and 0 <= c <= 255 for c in value),
                    all(isinstance(c, float) and 0.0 <= c <= 1.0 for c in value),
                ]
            )
        ):
            return True

        if isinstance(value, str) and value.startswith("#"):
            hex_val = value[1:]
            if len(hex_val) in (3, 4, 6, 8) and all(
                c in "0123456789abcdefABCDEF" for c in hex_val
            ):
                return True

        return False


class AnvilDisplay:
    @staticmethod
    def copyright():
        click.echo(
            "\n".join(
                [
                    f"{click.style('Anvil', 'cyan')} {click.style(__version__, 'cyan')} · © 2026 StarkTMA · MIT License"
                    "",
                ]
            )
        )

    @staticmethod
    def project_display(display_name: str, target: str, preview: bool):
        click.echo(
            "\n".join(
                [
                    f"Project: {display_name}.",
                    f"Target: {'Add-On' if target == 'addon' else 'World'}.",
                    f"Minecraft: {"Release" if not preview else "Preview"}.",
                    "",
                ]
            )
        )


def clamp(value: float | int, _min: float | int, _max: float | int) -> float | int:
    """
    Clamps a value between a minimum and maximum limit.

    Args:
        value (float | int): The value to be clamped.
        _min (float | int): The lower limit.
        _max (float | int): The upper limit.

    Returns:
        float: The clamped value.
    """
    return max(min(_max, value), _min)


def frange(start: float, stop: float, num: int = 1) -> list[float]:
    """
    Generate a list of interpolated float values between start and stop.

    Args:
        start (float): The starting value.
        stop (float): The ending value.
        num (int, optional): The number of values to generate. Defaults to 1.

    Returns:
        list[float]: A list of interpolated values between start and stop.
    """
    count = int(num)
    if count < 0:
        raise ValueError(f"Number of values must be non-negative, got {num}.")
    if count == 0:
        return []
    if count == 1:
        return [round(float(start), 2)]
    step = (stop - start) / (count - 1)
    return [round(start + i * step, 2) for i in range(count)]


def _split_command(command: str) -> list[str]:
    """Splits a command string into an argv list without invoking a shell."""
    tokens = shlex.split(command, posix=(sys.platform != "win32"))
    if sys.platform == "win32":
        stripped: list[str] = []
        for token in tokens:
            if len(token) >= 2 and token[0] == token[-1] and token[0] in ('"', "'"):
                stripped.append(token[1:-1])
            else:
                stripped.append(token)
        return stripped
    return tokens


def resolve_executable(executable: str | os.PathLike[str]) -> str:
    """Resolves an executable name via PATH (including Windows `.cmd`/`.bat` shims)."""
    text = os.fspath(executable)
    return shutil.which(text) or text


def is_npm_package_installed(package: str, root: Path | None = None) -> bool:
    """Returns True when `package` is installed under `node_modules`."""
    base = root or Path.cwd()
    return (
        base / "node_modules" / Path(*package.split("/")) / "package.json"
    ).is_file()


def _read_package_json(root: Path | None = None) -> dict[str, Any]:
    """Reads and parses `package.json` as a dict, returning `{}` on failure."""
    pkg_path = (root or Path.cwd()) / "package.json"
    if not pkg_path.is_file():
        return {}
    try:
        data = orjson.loads(pkg_path.read_bytes())
    except OSError, orjson.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def declared_npm_packages(root: Path | None = None) -> list[str]:
    """Returns deduplicated dependency names declared in `package.json`."""
    data = _read_package_json(root)
    if not data:
        return []
    packages: list[str] = []
    seen: set[str] = set()
    for section in ("dependencies", "devDependencies"):
        deps = data.get(section)
        if not isinstance(deps, dict):
            continue
        for name in deps:
            if isinstance(name, str) and name not in seen:
                seen.add(name)
                packages.append(name)
    return packages


def declared_npm_dev_packages(root: Path | None = None) -> set[str]:
    """Returns package names declared only under `devDependencies` in `package.json`."""
    data = _read_package_json(root)
    if not data:
        return set()
    deps = data.get("dependencies")
    regular = (
        {name for name in deps if isinstance(name, str)}
        if isinstance(deps, dict)
        else set()
    )
    dev_deps = data.get("devDependencies")
    if not isinstance(dev_deps, dict):
        return set()
    return {name for name in dev_deps if isinstance(name, str) and name not in regular}


def prompt_install_npm_packages(
    packages: Sequence[str],
    *,
    only_missing: bool = False,
    root: Path | None = None,
    before_install: Callable[[], None] | None = None,
    dev_packages: Collection[str] = (),
) -> list[str]:
    """Prompts the user for each npm package and installs the accepted ones."""
    candidates = (
        [pkg for pkg in packages if not is_npm_package_installed(pkg, root)]
        if only_missing
        else list(packages)
    )
    if not candidates:
        return []

    selected: list[str] = []
    for pkg in candidates:
        pkg_label = click.style(pkg, fg="cyan", bold=True)
        prompt = (
            f"{click.style('[WARN]:', fg='yellow')} Missing npm package {pkg_label}. Install it?"
            if only_missing
            else f"{click.style('[INFO]:', fg='cyan')} Install npm package {pkg_label}?"
        )
        if click.confirm(prompt, default=True):
            selected.append(pkg)

    if not selected:
        return []

    if before_install is not None:
        before_install()

    npm = shutil.which("npm")
    if npm is None:
        click.echo(
            click.style(
                "[ERROR]: npm was not found on PATH. Unable to install npm packages.",
                fg="red",
            ),
            err=True,
        )
        return []

    dev_set = set(dev_packages)
    regular_selected = [pkg for pkg in selected if pkg not in dev_set]
    dev_selected = [pkg for pkg in selected if pkg in dev_set]

    if regular_selected:
        packages_list = ", ".join(
            click.style(pkg, fg="cyan") for pkg in regular_selected
        )
        click.echo(
            f"{click.style('[INFO]:', fg='cyan')} Installing npm packages... [{packages_list}]"
        )
        process_subcommand(
            [npm, "install", *regular_selected],
            f"Unable to install npm packages [{', '.join(regular_selected)}].",
        )

    if dev_selected:
        packages_list = ", ".join(click.style(pkg, fg="cyan") for pkg in dev_selected)
        click.echo(
            f"{click.style('[INFO]:', fg='cyan')} Installing npm dev packages... [{packages_list}]"
        )
        process_subcommand(
            [npm, "install", "--save-dev", *dev_selected],
            f"Unable to install npm dev packages [{', '.join(dev_selected)}].",
        )
    return selected


def process_subcommand(
    command: Sequence[str | os.PathLike[str]] | str,
    error_handle: str = "Error",
    exit_on_error: bool = False,
):
    """Executes a subprocess command without a shell and with error handling.

    Args:
        command (Sequence[str | os.PathLike[str]] | str): The command and arguments to execute.
        error_handle (str, optional): Error message prefix. Defaults to "Error".
        exit_on_error (bool, optional): Exit with the subprocess return code on
            failure instead of continuing (needed for CI so a failed build fails the job).
    """
    argv = (
        _split_command(command)
        if isinstance(command, str)
        else [os.fspath(part) for part in command]
    )
    if not argv:
        click.echo(click.style(f"{error_handle}: Empty command.", fg="red"), err=True)
        if exit_on_error:
            sys.exit(1)
        return

    argv[0] = resolve_executable(argv[0])
    try:
        subprocess.run(argv, check=True)
    except subprocess.CalledProcessError as e:
        click.echo(click.style(f"{error_handle}: {e}", fg="red"), err=True)
        if exit_on_error:
            sys.exit(e.returncode or 1)
    except (FileNotFoundError, OSError) as e:
        click.echo(click.style(f"{error_handle}: {e}", fg="red"), err=True)
        if exit_on_error:
            sys.exit(1)


def salt_from_str(s: str) -> int:
    """Generates a hash value from a string for use as a random seed.

    Args:
        s (str): The input string to hash.

    Returns:
        int: A hash value derived from the input string.
    """
    h = 0
    for ch in s:
        h = (h * 131 + ord(ch)) % 1_000_000
    return h
