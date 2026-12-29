import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

import click

from anvil.__version__ import __version__
from anvil.lib import scaffold
from anvil.lib.config import (
    Config,
    ConfigExportTarget,
    ConfigOption,
    ConfigSection,
    com_mojang_path,
    resolve_export_target,
    validate_namespace_project_name,
)
from anvil.lib.format_versions import MANIFEST_BUILD
from anvil.lib.lib import (
    SCRIPT_API_DEV_PACKAGES,
    SCRIPT_API_PACKAGES,
    AnvilDisplay,
    AnvilIO,
    AnvilValidator,
    Directory,
    process_subcommand,
    prompt_install_npm_packages,
)


def handle_configuration(
    namespace: str,
    project_name: str,
    display_name: str,
    preview: bool,
    scriptapi: bool,
    addon: bool,
):
    config = Config(allow_missing=True)

    config.add_option(
        ConfigSection.PACKAGE, ConfigOption.NAMESPACE, namespace, save=False
    )
    config.add_option(
        ConfigSection.PACKAGE, ConfigOption.PROJECT_NAME, project_name, save=False
    )
    config.add_option(
        ConfigSection.PACKAGE, ConfigOption.COMPANY, namespace.title(), save=False
    )
    config.add_option(
        ConfigSection.PACKAGE, ConfigOption.DISPLAY_NAME, display_name, save=False
    )
    config.add_option(
        ConfigSection.PACKAGE,
        ConfigOption.PROJECT_DESCRIPTION,
        f"{display_name} Packs",
        save=False,
    )
    config.add_option(
        ConfigSection.PACKAGE,
        ConfigOption.BEHAVIOUR_DESCRIPTION,
        f"{display_name} behavior Pack",
        save=False,
    )
    config.add_option(
        ConfigSection.PACKAGE,
        ConfigOption.RESOURCE_DESCRIPTION,
        f"{display_name} Resource Pack",
        save=False,
    )
    config.add_option(
        ConfigSection.PACKAGE,
        ConfigOption.TARGET,
        "addon" if addon else "world",
        save=False,
    )

    config.add_option(ConfigSection.MANIFEST, ConfigOption.RELEASE, "1.0.0", save=False)
    config.add_option(
        ConfigSection.MANIFEST, ConfigOption.RP_UUID, [str(uuid.uuid4())], save=False
    )
    config.add_option(
        ConfigSection.MANIFEST, ConfigOption.BP_UUID, [str(uuid.uuid4())], save=False
    )
    config.add_option(
        ConfigSection.MANIFEST, ConfigOption.PACK_UUID, str(uuid.uuid4()), save=False
    )
    config.add_option(
        ConfigSection.MANIFEST,
        ConfigOption.DATA_MODULE_UUID,
        str(uuid.uuid4()),
        save=False,
    )
    config.add_option(
        ConfigSection.MANIFEST,
        ConfigOption.RESOURCE_MODULE_UUID,
        str(uuid.uuid4()),
        save=False,
    )

    config.add_option(
        ConfigSection.FEATURES, ConfigOption.SCRIPT_API, scriptapi, save=False
    )
    config.add_option(
        ConfigSection.FEATURES, ConfigOption.SCRIPT_UI, scriptapi, save=False
    )
    config.add_option(ConfigSection.FEATURES, ConfigOption.PBR, False, save=False)
    config.add_option(
        ConfigSection.FEATURES, ConfigOption.RANDOM_SEED, False, save=False
    )
    config.add_option(ConfigSection.FEATURES, ConfigOption.PREVIEW, preview, save=False)
    config.add_option(
        ConfigSection.FEATURES, ConfigOption.EXPERIMENTAL, False, save=False
    )

    config.add_option(
        ConfigSection.BUILD,
        ConfigOption.ENTRY_POINT,
        "scripts/python/main.py",
        save=False,
    )
    config.add_option(ConfigSection.BUILD, ConfigOption.MINIFY, False, save=False)
    config.add_option(ConfigSection.BUILD, ConfigOption.BRARCHIVE, False, save=False)
    config.add_option(ConfigSection.BUILD, ConfigOption.ADD_STAMP, True, save=False)
    config.add_option(ConfigSection.BUILD, ConfigOption.STRICT_RULES, True, save=False)
    export_target = (
        ConfigExportTarget.LOCAL.value
        if sys.platform != "win32"
        else (
            ConfigExportTarget.PREVIEW.value
            if preview
            else ConfigExportTarget.RELEASE.value
        )
    )
    config.add_option(
        ConfigSection.BUILD, ConfigOption.EXPORT_TARGET, export_target, save=False
    )
    config.add_option(ConfigSection.BUILD, ConfigOption.MCADDON, False, save=False)
    config.add_option(ConfigSection.BUILD, ConfigOption.MCWORLD, False, save=False)
    config.add_option(ConfigSection.BUILD, ConfigOption.ZIP, False, save=False)
    config.add_option(ConfigSection.BUILD, ConfigOption.TECH_NOTES, False, save=False)
    config.add_option(ConfigSection.BUILD, ConfigOption.ADDON_TAG, False, save=False)
    config.add_option(ConfigSection.BUILD, ConfigOption.OVERLAY, False, save=False)

    config.add_option(
        ConfigSection.ANVIL,
        ConfigOption.LAST_CHECK,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        save=False,
    )
    config.add_option(
        ConfigSection.ANVIL, ConfigOption.VANILLA_VERSION, MANIFEST_BUILD, save=False
    )
    config.add_option(
        ConfigSection.ANVIL, ConfigOption.ANVIL_VERSION, __version__, save=False
    )

    return config


def create_directories_from_tree(tree: dict) -> None:
    """
    Recursively creates directories based on the structure of a tree.

    Args:
        tree (dict): The tree structure representing the directories.

    Returns:
        None
    """

    def find_key(tree: dict, path: Path, a: list) -> list:
        """
        Recursively finds keys in the tree structure.

        Args:
            tree (dict): The tree structure.
            path (Path): The current path.
            a (list): The list to store the found keys.

        Returns:
            list: The list of found keys.
        """
        for key, value in tree.items():
            if isinstance(value, dict):
                find_key(value, path / key, a)
            if value == {}:
                a.append(path / key)
        return a

    directories = find_key(tree, Path(), a=[])
    for directory in directories:
        Directory.create(directory)


def handle_script(
    config: Config,
    namespace: str,
    project_name: str,
    DEV_BEH_DIR: Path,
    WORKING_DIR: Path,
    vscode: bool,
) -> None:
    click.echo("Initiating ScriptingAPI modules")

    script_uuid = str(uuid.uuid4())
    config.add_option(
        ConfigSection.MANIFEST, ConfigOption.DATA_MODULE_UUID, script_uuid
    )
    config.add_option(
        ConfigSection.BUILD, ConfigOption.JS_BUNDLE_SCRIPT, "node esbuild.js"
    )
    DEV_BEH_DIR = (
        DEV_BEH_DIR
        / f"BP_{config.get_option(ConfigSection.PACKAGE, ConfigOption.PROJECT_NAME)}"
    )

    AnvilIO.file(
        "package.json",
        scaffold.package_json(
            project_name,
            "1.0.0",
            str(config.get_option(ConfigSection.PACKAGE, ConfigOption.DISPLAY_NAME))
            + " Essentials",
            config.get_option(ConfigSection.PACKAGE, ConfigOption.COMPANY),
        ),
        "",
        "w",
        stamp=False,
    )
    AnvilIO.file("tsconfig.json", scaffold.tsconfig(DEV_BEH_DIR), "", "w", stamp=False)
    AnvilIO.file(
        "esbuild.js",
        scaffold.esbuild_js(),
        "",
        "w",
        stamp=False,
    )
    AnvilIO.file(
        "constants.ts",
        scaffold.ts_constants(),
        Path("scripts", "javascript"),
        "w",
    )
    AnvilIO.file(
        "main.ts",
        'import { world, system } from "@minecraft/server";\n',
        Path("scripts", "javascript"),
        "w",
    )
    if vscode:
        AnvilIO.file(
            "launch.json",
            scaffold.vscode_launch(
                DEV_BEH_DIR / "scripts",
                WORKING_DIR / "scripts" / "javascript",
                script_uuid,
                project_name,
            ),
            ".vscode",
            "w",
            stamp=False,
        )

    prompt_install_npm_packages(
        SCRIPT_API_PACKAGES, dev_packages=SCRIPT_API_DEV_PACKAGES
    )


@click.command(help="Initiate an Anvil project")
@click.argument("namespace")
@click.argument("project_name")
@click.option(
    "--preview",
    is_flag=True,
    default=False,
    show_default=True,
    help="Generates the project in Minecraft Preview com.mojang.",
)
@click.option(
    "--scriptapi",
    is_flag=True,
    default=False,
    show_default=True,
    help="Adds dependencies support of ScriptAPI.",
)
@click.option(
    "--addon",
    is_flag=True,
    default=False,
    show_default=True,
    help="Sets this package as an addon, comes with many restrictions.",
)
@click.option(
    "--vscode",
    is_flag=True,
    default=False,
    show_default=True,
    help="Adds support for Visual Studio Code.",
)
@click.option(
    "--workflow",
    is_flag=True,
    default=False,
    show_default=True,
    help="Adds the GitHub workflows that build and release the project.",
)
def init(
    namespace: str,
    project_name: str,
    preview: bool = False,
    scriptapi: bool = False,
    addon: bool = False,
    vscode: bool = False,
    workflow: bool = False,
) -> None:
    validate_namespace_project_name(namespace, project_name, addon)
    display_name = project_name.title().replace("-", " ").replace("_", " ")
    AnvilDisplay.copyright()
    click.echo(f"Initiating {display_name}")
    config = handle_configuration(
        namespace, project_name, display_name, preview, scriptapi, addon
    )
    create_directories_from_tree(
        {
            project_name: {
                "assets": {
                    "structures": {},
                    "bbmodels": {},
                    "textures": {
                        "environment": {},
                        "items": {},
                        "ui": {},
                    },
                    "sounds": {},
                    "particles": {},
                    "skins": {},
                },
                "scripts": {"javascript": {}, "python": {}},
                "world": {},
                "marketing": {},
                "output": {},
            }
        }
    )
    os.chdir(project_name)
    config.save()
    WORKING_DIR = Path.cwd()
    export_target = resolve_export_target(
        config.get_option(ConfigSection.BUILD, ConfigOption.EXPORT_TARGET)
    )
    COM_MOJANG = com_mojang_path(export_target)

    DEV_RES_DIR = COM_MOJANG / "development_resource_packs"
    DEV_BEH_DIR = COM_MOJANG / "development_behavior_packs"

    AnvilIO.file("main.py", scaffold.main_py(), Path("scripts", "python"), "w")
    AnvilIO.file(".gitignore", scaffold.gitignore(), "", "w", stamp=False)
    AnvilIO.file(".editorconfig", scaffold.editorconfig(), "", "w", stamp=False)
    if workflow:
        scaffold.write_github_workflows(project_name)
    if scriptapi:
        handle_script(config, namespace, project_name, DEV_BEH_DIR, WORKING_DIR, vscode)
    if vscode:
        workspace_file = f"{project_name}.code-workspace"
        workspace_dir = WORKING_DIR
        AnvilIO.file(
            workspace_file,
            scaffold.code_workspace(
                project_name,
                WORKING_DIR,
                preview,
                dev_res_path=DEV_RES_DIR,
                dev_beh_path=DEV_BEH_DIR,
            ),
            workspace_dir,
            "w",
            stamp=False,
        )
        workspace_full_path = workspace_dir / workspace_file
        if sys.platform == "win32":
            try:
                os.startfile(workspace_full_path)
            except OSError as e:
                click.echo(
                    click.style(
                        f"[ERROR]: Unable to start the project vscode workspace: {e}",
                        fg="red",
                    ),
                    err=True,
                )
        elif sys.platform == "darwin":
            process_subcommand(
                ["open", str(workspace_full_path)],
                "Unable to start the project vscode workspace",
            )
        else:
            process_subcommand(
                ["xdg-open", str(workspace_full_path)],
                "Unable to start the project vscode workspace",
            )
