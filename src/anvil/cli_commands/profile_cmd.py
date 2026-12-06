import shutil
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
                "[ERROR]: No valid Anvil project found, to create a new project run: `anvil create --help`",
                fg="red",
            ),
            err=True,
        )
        sys.exit(1)

    config = Config()
    entry_point = config.get_option(ConfigSection.BUILD, ConfigOption.ENTRY_POINT, None)
    if not entry_point:
        click.echo(
            click.style(
                "[ERROR]: No entry point found in the Anvil project configuration.",
                fg="red",
            ),
            err=True,
        )
        sys.exit(1)
    if shutil.which("py-spy") is None:
        click.echo(
            click.style(
                "[ERROR]: py-spy was not found on PATH. Install it with 'pip install mcanvil[profile]'.",
                fg="red",
            ),
            err=True,
        )
        sys.exit(1)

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
        exit_on_error=True,
    )
