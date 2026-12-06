import shutil
import sys
from pathlib import Path

import click

from anvil.lib.config import (
    CONFIG_FILE,
    Config,
    ConfigExportTarget,
    ConfigOption,
    ConfigPackageTarget,
    ConfigSection,
    com_mojang_path,
    resolve_export_target,
    upgrade_config_data,
)


def _resolve_com_mojang(config: Config) -> tuple[dict, Path]:
    data = config.to_dict()
    upgrade_config_data(data)
    default_target = (
        ConfigExportTarget.LOCAL.value
        if sys.platform != "win32"
        else ConfigExportTarget.RELEASE.value
    )
    raw_target = data.get(ConfigSection.BUILD, {}).get(
        ConfigOption.EXPORT_TARGET, default_target
    )
    return data, com_mojang_path(resolve_export_target(raw_target))


def get_project_dev_pack_paths(config: Config) -> list[Path]:
    """Returns the current project's development pack directories."""
    data, com_mojang = _resolve_com_mojang(config)
    project_name = data[ConfigSection.PACKAGE][ConfigOption.PROJECT_NAME]

    return [
        com_mojang / "development_resource_packs" / f"RP_{project_name}",
        com_mojang / "development_behavior_packs" / f"BP_{project_name}",
    ]


def get_project_dev_world_path(config: Config) -> Path | None:
    """Returns the current project's development world directory for world targets."""
    data, com_mojang = _resolve_com_mojang(config)
    target = data.get(ConfigSection.PACKAGE, {}).get(
        ConfigOption.TARGET, ConfigPackageTarget.WORLD.value
    )
    if target != ConfigPackageTarget.WORLD:
        return None
    project_name = data[ConfigSection.PACKAGE][ConfigOption.PROJECT_NAME]
    return com_mojang / "minecraftWorlds" / project_name


@click.command(help="Clear the current project's development packs")
def clear() -> None:
    if not CONFIG_FILE.exists():
        click.echo(
            click.style(
                "[ERROR]: No valid Anvil project found, to create a new project run: `anvil create --help`",
                fg="red",
            ),
            err=True,
        )
        sys.exit(1)

    config = Config()

    targets = [path for path in get_project_dev_pack_paths(config) if path.is_dir()]
    world_path = get_project_dev_world_path(config)
    if world_path is not None and world_path.is_dir():
        targets.append(world_path)

    if not targets:
        click.echo(
            click.style(
                "\r[INFO]: No project development packs found to clear.",
                fg="yellow",
            )
        )
        return
    click.echo("The following project development directories were found:")
    for target in targets:
        click.echo(f" - {target}")
    if not click.confirm("Delete these development directories", default=False):
        click.echo(
            click.style(
                "\r[INFO]: Clear operation cancelled.",
                fg="yellow",
            )
        )
        return

    cleared = 0
    failed = False
    for target in targets:
        try:
            shutil.rmtree(target)
            cleared += 1
        except OSError as e:
            failed = True
            click.echo(
                click.style(
                    f"[ERROR]: Unable to delete '{target}': {e}",
                    fg="red",
                ),
                err=True,
            )

    if cleared:
        click.echo(
            click.style(
                f"\r[INFO]: Cleared {cleared} project development directory(s).",
                fg="green",
            )
        )
    if failed:
        sys.exit(1)
