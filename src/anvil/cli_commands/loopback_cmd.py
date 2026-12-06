import webbrowser

import click

from anvil.lib.lib import process_subcommand


@click.command(help="Enable loopback for Minecraft UWP")
def loopback() -> None:
    process_subcommand(
        [
            "CheckNetIsolation",
            "LoopbackExempt",
            "-a",
            "-n=Microsoft.MinecraftUWP_8wekyb3d8bbwe",
        ],
        "Unable to enable loopback for Minecraft.",
    )
    if not webbrowser.open("http://localhost:7003/"):
        click.echo(
            click.style(
                "[ERROR]: Unable to open loopback URL 'http://localhost:7003/'.",
                fg="red",
            ),
            err=True,
        )
