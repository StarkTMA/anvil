import sys
import webbrowser

import click

from anvil.lib.lib import process_subcommand

MINECRAFT_RELEASE_PFN = "Microsoft.MinecraftUWP_8wekyb3d8bbwe"
MINECRAFT_PREVIEW_PFN = "Microsoft.MinecraftWindowsBeta_8wekyb3d8bbwe"
LOOPBACK_TEST_URL = "http://localhost:7003/"


@click.command(help="Enable loopback for Minecraft UWP")
@click.option(
    "--preview",
    is_flag=True,
    default=False,
    show_default=True,
    help="Target Minecraft Preview instead of Release.",
)
def loopback(preview: bool = False) -> None:
    if sys.platform != "win32":
        click.echo(
            click.style(
                "[ERROR]: Loopback exemption is only supported on Windows.", fg="red"
            ),
            err=True,
        )
        sys.exit(1)

    pfn = MINECRAFT_PREVIEW_PFN if preview else MINECRAFT_RELEASE_PFN
    process_subcommand(
        [
            "CheckNetIsolation",
            "LoopbackExempt",
            "-a",
            f"-n={pfn}",
        ],
        "Unable to enable loopback for Minecraft.",
        exit_on_error=True,
    )
    if not webbrowser.open(LOOPBACK_TEST_URL):
        click.echo(
            click.style(
                f"[ERROR]: Unable to open loopback URL '{LOOPBACK_TEST_URL}'.", fg="red"
            ),
            err=True,
        )
