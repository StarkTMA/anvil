import sys
from pathlib import Path

import click

from anvil.lib import scaffold
from anvil.lib.config import CONFIG_FILE, Config, ConfigOption, ConfigSection
from anvil.lib.lib import (
    SCRIPT_API_DEV_PACKAGES,
    SCRIPT_API_PACKAGES,
    AnvilIO,
    declared_npm_dev_packages,
    declared_npm_packages,
    process_subcommand,
    prompt_install_npm_packages,
)


@click.command(help="Build an Anvil project")
@click.option(
    "--js-only",
    is_flag=True,
    default=False,
    show_default=True,
    help="Compile only the JavaScript/TypeScript scripts and pack manifests.",
)
@click.option(
    "--noarch",
    is_flag=True,
    default=False,
    show_default=True,
    help="Skip archive steps (zip, mcaddon, mcworld).",
)
@click.option(
    "--nocompile",
    is_flag=True,
    default=False,
    show_default=True,
    help="Skip compiling packs and assets.",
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

    if not nocompile:
        uses_scriptapi = bool(
            config.get_option(ConfigSection.FEATURES, ConfigOption.SCRIPT_API, False)
            or config.get_option(ConfigSection.FEATURES, ConfigOption.SCRIPT_UI, False)
        )
        if uses_scriptapi:
            declared = declared_npm_packages()
            if declared:
                candidates = declared
                dev_packages = declared_npm_dev_packages()
            else:
                candidates = SCRIPT_API_PACKAGES
                dev_packages = SCRIPT_API_DEV_PACKAGES

            def ensure_package_json() -> None:
                if not Path("package.json").exists():
                    project_name = str(
                        config.get_option(
                            ConfigSection.PACKAGE,
                            ConfigOption.PROJECT_NAME,
                            "anvil_project",
                        )
                    )
                    release = str(
                        config.get_option(
                            ConfigSection.MANIFEST, ConfigOption.RELEASE, "1.0.0"
                        )
                    )
                    description = str(
                        config.get_option(
                            ConfigSection.PACKAGE,
                            ConfigOption.PROJECT_DESCRIPTION,
                            "",
                        )
                    )
                    company = str(
                        config.get_option(
                            ConfigSection.PACKAGE, ConfigOption.COMPANY, ""
                        )
                    )
                    AnvilIO.file(
                        "package.json",
                        scaffold.package_json(
                            project_name, release, description, company
                        ),
                        "",
                        "w",
                        stamp=False,
                    )

            prompt_install_npm_packages(
                candidates,
                only_missing=True,
                before_install=ensure_package_json,
                dev_packages=dev_packages,
            )

    command: list[str] = [sys.executable, str(entry_point)]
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
        command,
        "Unable to run the anvil project.",
        exit_on_error=True,
    )
