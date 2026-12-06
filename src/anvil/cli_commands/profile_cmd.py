import sys
from pathlib import Path

import click

from anvil.lib.config import CONFIG_FILE, Config, ConfigOption, ConfigSection
from anvil.lib.lib import process_subcommand


@click.command(help="Profile the current Anvil project")
def profile() -> None:
    if not CONFIG_FILE.exists():
        click.echo(
            click.style(
                "No valid Anvil project found, to create a new project run: `anvil create --help`",
                fg="yellow",
            )
        )
        return None

    config = Config()
    entry_point = config.get_option(ConfigSection.BUILD, ConfigOption.ENTRY_POINT)
    if not entry_point:
        click.echo(
            click.style(
                "\r[INFO]: No entry point found in the Anvil project configuration.",
                fg="yellow",
            )
        )
        return
    output_path = Path("output", "anvil_trace.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    process_subcommand(
        [
            "py-spy",
            "record",
            "-o",
            str(output_path),
            "--format",
            "speedscope",
            "--",
            sys.executable,
            str(entry_point),
        ],
        "Unable to profile the anvil project.",
    )
