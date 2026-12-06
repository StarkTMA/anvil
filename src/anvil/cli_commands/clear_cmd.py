import copy
import shutil
import sys
from pathlib import Path

import click

from anvil.lib.config import (
    CONFIG_FILE,
    Config,
    ConfigExportTarget,
    ConfigOption,
    ConfigSection,
    com_mojang_path,
    resolve_export_target,
    upgrade_config_data,
)


def get_project_dev_pack_paths(config: Config) -> list[Path]:
    """Returns the current project's development pack directories."""
    data = copy.deepcopy(config._config)
    upgrade_config_data(data)
    project_name = data[ConfigSection.PACKAGE][ConfigOption.PROJECT_NAME]
    default_target = (
        ConfigExportTarget.LOCAL.value
        if sys.platform != "win32"
        else ConfigExportTarget.RELEASE.value
    )
    raw_target = data.get(ConfigSection.BUILD, {}).get(
        ConfigOption.EXPORT_TARGET, default_target
    )
    com_mojang = com_mojang_path(resolve_export_target(raw_target))

    return [
        com_mojang / "development_resource_packs" / f"RP_{project_name}",
        com_mojang / "development_behavior_packs" / f"BP_{project_name}",
    ]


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

    pack_paths = [path for path in get_project_dev_pack_paths(config) if path.is_dir()]
    if not pack_paths:
        click.echo(
            click.style(
                "\r[INFO]: No project development packs found to clear.",
                fg="yellow",
            )
        )
        return
    click.echo("The following project development packs were found:")
    for pack_path in pack_paths:
        click.echo(f" - {pack_path}")
    if not click.confirm("Delete these development packs", default=False):
        click.echo(
            click.style(
                "\r[INFO]: Clear operation cancelled.",
                fg="yellow",
            )
        )
        return
    for pack_path in pack_paths:
        shutil.rmtree(pack_path)
    click.echo(
        click.style(
            f"\r[INFO]: Cleared {len(pack_paths)} project development pack(s).",
            fg="green",
        )
    )
