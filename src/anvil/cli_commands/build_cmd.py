import sys

import click

from anvil.lib.config import CONFIG_FILE, Config, ConfigOption, ConfigSection
from anvil.lib.lib import process_subcommand


@click.command(help="Build an Anvil project")
@click.option(
    "--js-only",
    is_flag=True,
    default=False,
    show_default=True,
    help="Skip archive steps (zip, mcaddon, etc.).",
)
@click.option(
    "--noarch",
    is_flag=True,
    default=False,
    show_default=True,
    help="Skip archive steps (zip, mcaddon, etc.).",
)
@click.option(
    "--nocompile",
    is_flag=True,
    default=False,
    show_default=True,
    help="Skip archive steps (zip, mcaddon, etc.).",
)
@click.option(
    "--mcaddon",
    is_flag=True,
    default=False,
    show_default=True,
    help="Build the project as a Minecraft Addon.",
)
@click.option(
    "--mcworld",
    is_flag=True,
    default=False,
    show_default=True,
    help="Build the project as a Minecraft World.",
)
@click.option(
    "--zip",
    is_flag=True,
    default=False,
    show_default=True,
    help="Build the project as a zip file.",
)
@click.option(
    "--tech-notes",
    is_flag=True,
    default=False,
    show_default=True,
    help="Generate technical notes for the project.",
)
@click.option(
    "--workflow",
    is_flag=True,
    default=False,
    show_default=True,
    help="Write or refresh the project's GitHub release workflows.",
)
@click.option(
    "--minify",
    is_flag=True,
    default=False,
    show_default=True,
    help="Minify the project's JSON and JavaScript files.",
)
@click.option(
    "--brarchive",
    is_flag=True,
    default=False,
    show_default=True,
    help="Bake the packs into .brarchive files, like Minecraft's own packs. Turns on --minify and leaves out the Anvil stamps.",
)
@click.option(
    "--no-brarchive",
    is_flag=True,
    default=False,
    show_default=True,
    help="Leave the packs loose even when the project config turns brarchive on.",
)
@click.option(
    "--clean",
    is_flag=True,
    default=False,
    show_default=True,
    help="Compile a clean new build (Clears previous build artifacts).",
)
@click.option(
    "--debug",
    is_flag=True,
    default=False,
    show_default=True,
    help="Enable debug mode for the build process.",
)
def build(
    js_only: bool,
    nocompile: bool,
    noarch: bool,
    mcaddon: bool,
    mcworld: bool,
    zip: bool,
    tech_notes: bool,
    workflow: bool,
    minify: bool,
    brarchive: bool,
    no_brarchive: bool,
    clean: bool,
    debug: bool,
) -> None:
    if brarchive and no_brarchive:
        raise click.UsageError(
            "--brarchive and --no-brarchive cannot be used together."
        )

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

    command = [f'"{sys.executable}" "{entry_point}"']
    if js_only:
        command.append("--js-only")
    if nocompile:
        command.append("--nocompile")
    if noarch:
        command.append("--noarch")
    if mcaddon:
        command.append("--mcaddon")
    if mcworld:
        command.append("--mcworld")
    if zip:
        command.append("--zip")
    if tech_notes:
        command.append("--tech-notes")
    if workflow:
        command.append("--workflow")
    if minify or brarchive:
        command.append("--minify")
    if brarchive:
        command.append("--brarchive")
    if no_brarchive:
        command.append("--no-brarchive")
    if clean:
        command.append("--clean")
    if debug:
        command.append("--debug")

    process_subcommand(
        " ".join(command),
        "Unable to run the anvil project.",
        exit_on_error=True,
    )
