import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import click
import orjson
import pytest
from click.testing import CliRunner

from anvil.api.core import core
from anvil.cli_commands import (
    build_cmd,
    clear_cmd,
    init_cmd,
    loopback_cmd,
    process_sounds,
    profile_cmd,
)
from anvil.lib import config, lib, scaffold


def _write_project_config(
    root: Path,
    *,
    scriptapi: bool = False,
    scriptui: bool = False,
    entry_point: str = "scripts/python/main.py",
) -> None:
    data = {
        "package": {
            "namespace": "test",
            "project_name": "test_proj",
            "company": "TestCo",
            "display_name": "Test Proj",
            "project_description": "desc",
            "behavior_description": "bp",
            "resource_description": "rp",
        },
        "manifest": {"release": "1.0.0"},
        "features": {
            "scriptapi": scriptapi,
            "scriptui": scriptui,
        },
        "build": {
            "entry_point": entry_point,
            "export_target": "local",
        },
    }
    (root / "anvilconfig.json").write_bytes(orjson.dumps(data))


def _create_installed_package(root: Path, package: str) -> None:
    pkg_dir = root / "node_modules" / Path(*package.split("/"))
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "package.json").write_text(
        '{"name": "' + package + '"}', encoding="utf-8"
    )


# ---------------------------------------------------------------------------
# process_subcommand & _split_command
# ---------------------------------------------------------------------------


def test_process_subcommand_uses_argv_list_without_shell(monkeypatch):
    recorded: list[tuple[object, dict]] = []

    def fake_run(cmd, **kwargs):
        recorded.append((cmd, kwargs))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(
        shutil, "which", lambda name: f"C:/Tools/{name}.cmd" if name == "npm" else None
    )

    lib.process_subcommand(["npm", "install", 'pkg" & calc & "'])

    assert len(recorded) == 1
    cmd, kwargs = recorded[0]
    assert cmd == ["C:/Tools/npm.cmd", "install", 'pkg" & calc & "']
    assert kwargs.get("shell", False) is False
    assert kwargs.get("check") is True


def test_process_subcommand_handles_missing_executable(monkeypatch):
    def fake_run(cmd, **kwargs):
        raise FileNotFoundError("not found")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(shutil, "which", lambda name: None)

    lib.process_subcommand(["missing-tool", "--flag"], "Tool failed")

    with pytest.raises(SystemExit) as exc:
        lib.process_subcommand(
            ["missing-tool", "--flag"], "Tool failed", exit_on_error=True
        )
    assert exc.value.code == 1


# ---------------------------------------------------------------------------
# build_cmd (anvil build / run)
# ---------------------------------------------------------------------------


def test_build_passes_unquoted_argv_list_even_with_spaces_and_no_flags(
    tmp_path, monkeypatch
):
    entry = "scripts/my folder/main.py"
    _write_project_config(tmp_path, scriptapi=False, entry_point=entry)
    monkeypatch.chdir(tmp_path)

    fake_python = r"C:\Program Files\Python315\python.exe"
    monkeypatch.setattr(sys, "executable", fake_python)

    recorded: list[tuple[object, dict]] = []
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kwargs: recorded.append((cmd, kwargs))
        or SimpleNamespace(returncode=0),
    )

    result = CliRunner().invoke(build_cmd.build, [])

    assert result.exit_code == 0, result.output
    assert len(recorded) == 1
    cmd, kwargs = recorded[0]
    assert cmd == [fake_python, entry]
    assert kwargs.get("shell", False) is False


def test_build_does_not_prompt_npm_when_scriptapi_disabled(tmp_path, monkeypatch):
    _write_project_config(tmp_path, scriptapi=False, scriptui=False)
    monkeypatch.chdir(tmp_path)

    calls: list[object] = []
    monkeypatch.setattr(
        build_cmd, "process_subcommand", lambda cmd, *a, **k: calls.append(cmd)
    )
    monkeypatch.setattr(
        build_cmd,
        "prompt_install_npm_packages",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("Should not prompt")),
    )

    result = CliRunner().invoke(build_cmd.build, [])

    assert result.exit_code == 0, result.output
    assert len(calls) == 1


def test_build_prompts_only_missing_declared_npm_packages(tmp_path, monkeypatch):
    _write_project_config(tmp_path, scriptapi=True)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "package.json").write_bytes(
        orjson.dumps(
            {
                "dependencies": {
                    "@minecraft/server": "1.0.0",
                    "@minecraft/server-ui": "1.0.0",
                },
                "devDependencies": {"esbuild": "0.24.0"},
            }
        )
    )
    _create_installed_package(tmp_path, "@minecraft/server")

    prompted: list[str] = []
    monkeypatch.setattr(
        lib.click,
        "confirm",
        lambda text, default=True: prompted.append(click.unstyle(text))
        or ("@minecraft/server-ui." in click.unstyle(text)),
    )

    subcommands: list[object] = []
    monkeypatch.setattr(
        lib, "process_subcommand", lambda cmd, *a, **k: subcommands.append(cmd)
    )
    monkeypatch.setattr(
        build_cmd, "process_subcommand", lambda cmd, *a, **k: subcommands.append(cmd)
    )
    monkeypatch.setattr(
        shutil, "which", lambda name: "/usr/bin/npm" if name == "npm" else None
    )

    result = CliRunner().invoke(build_cmd.build, [])

    assert result.exit_code == 0, result.output
    assert len(prompted) == 2
    assert prompted[0].startswith("[WARN]:")
    assert "@minecraft/server-ui." in prompted[0]
    assert "esbuild." in prompted[1]
    assert all("@minecraft/server." not in p for p in prompted)
    assert subcommands[0] == ["/usr/bin/npm", "install", "@minecraft/server-ui"]
    assert subcommands[1] == [sys.executable, "scripts/python/main.py"]


def test_build_installs_missing_deps_and_dev_deps_separately(tmp_path, monkeypatch):
    _write_project_config(tmp_path, scriptapi=True)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "package.json").write_bytes(
        orjson.dumps(
            {
                "dependencies": {
                    "@minecraft/server": "1.0.0",
                    "@starktma/minecraft-utils": "1.0.0",
                },
                "devDependencies": {
                    "esbuild": "0.24.0",
                    "@minecraft/server": "1.0.0",
                },
            }
        )
    )

    monkeypatch.setattr(lib.click, "confirm", lambda text, default=True: True)

    subcommands: list[object] = []
    monkeypatch.setattr(
        lib, "process_subcommand", lambda cmd, *a, **k: subcommands.append(cmd)
    )
    monkeypatch.setattr(
        build_cmd, "process_subcommand", lambda cmd, *a, **k: subcommands.append(cmd)
    )
    monkeypatch.setattr(
        shutil, "which", lambda name: "/usr/bin/npm" if name == "npm" else None
    )

    result = CliRunner().invoke(build_cmd.build, [])

    assert result.exit_code == 0, result.output
    assert subcommands == [
        [
            "/usr/bin/npm",
            "install",
            "@minecraft/server",
            "@starktma/minecraft-utils",
        ],
        ["/usr/bin/npm", "install", "--save-dev", "esbuild"],
        [sys.executable, "scripts/python/main.py"],
    ]


def test_build_skips_npm_prompt_when_all_declared_packages_present(
    tmp_path, monkeypatch
):
    _write_project_config(tmp_path, scriptapi=True)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "package.json").write_bytes(
        orjson.dumps({"dependencies": {"@minecraft/server": "1.0.0"}})
    )
    _create_installed_package(tmp_path, "@minecraft/server")

    monkeypatch.setattr(
        lib.click,
        "confirm",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("Should not prompt")),
    )
    calls: list[object] = []
    monkeypatch.setattr(
        build_cmd, "process_subcommand", lambda cmd, *a, **k: calls.append(cmd)
    )

    result = CliRunner().invoke(build_cmd.build, [])

    assert result.exit_code == 0, result.output
    assert calls == [[sys.executable, "scripts/python/main.py"]]


def test_build_missing_package_json_falls_back_and_only_writes_if_accepted(
    tmp_path, monkeypatch
):
    _write_project_config(tmp_path, scriptapi=True)
    monkeypatch.chdir(tmp_path)

    # Decline all packages -> package.json must not be created and npm install not run
    monkeypatch.setattr(lib.click, "confirm", lambda text, default=True: False)
    npm_calls: list[object] = []
    build_calls: list[object] = []
    monkeypatch.setattr(
        lib, "process_subcommand", lambda cmd, *a, **k: npm_calls.append(cmd)
    )
    monkeypatch.setattr(
        build_cmd, "process_subcommand", lambda cmd, *a, **k: build_calls.append(cmd)
    )

    res_decline = CliRunner().invoke(build_cmd.build, [])
    assert res_decline.exit_code == 0, res_decline.output
    assert not (tmp_path / "package.json").exists()
    assert npm_calls == []
    assert len(build_calls) == 1

    # Accept one package -> package.json is written before npm install
    prompted_pkgs: list[str] = []
    monkeypatch.setattr(
        lib.click,
        "confirm",
        lambda text, default=True: prompted_pkgs.append(click.unstyle(text))
        or ("esbuild." in click.unstyle(text)),
    )
    monkeypatch.setattr(
        shutil, "which", lambda name: "/usr/bin/npm" if name == "npm" else None
    )

    res_accept = CliRunner().invoke(build_cmd.build, [])
    assert res_accept.exit_code == 0, res_accept.output
    assert len(prompted_pkgs) == len(lib.SCRIPT_API_PACKAGES)
    assert all(p.startswith("[WARN]:") for p in prompted_pkgs)
    assert (tmp_path / "package.json").is_file()
    assert npm_calls == [["/usr/bin/npm", "install", "--save-dev", "esbuild"]]


# ---------------------------------------------------------------------------
# init_cmd.handle_script
# ---------------------------------------------------------------------------


def test_init_handle_script_prompts_per_package_without_npm_init(tmp_path, monkeypatch):
    _write_project_config(tmp_path, scriptapi=True)
    monkeypatch.chdir(tmp_path)
    cfg = config.Config()

    prompts: list[str] = []
    monkeypatch.setattr(
        lib.click,
        "confirm",
        lambda text, default=True: prompts.append(click.unstyle(text))
        or (
            "@minecraft/server?" in click.unstyle(text)
            or "esbuild?" in click.unstyle(text)
        ),
    )
    calls: list[object] = []
    monkeypatch.setattr(
        lib, "process_subcommand", lambda cmd, *a, **k: calls.append(cmd)
    )
    monkeypatch.setattr(
        shutil, "which", lambda name: "/usr/bin/npm" if name == "npm" else None
    )

    init_cmd.handle_script(
        cfg,
        "test",
        "test_proj",
        tmp_path / "dev_bp",
        tmp_path,
        vscode=False,
    )

    assert len(prompts) == len(lib.SCRIPT_API_PACKAGES)
    assert all(p.startswith("[INFO]:") for p in prompts)
    assert calls == [
        ["/usr/bin/npm", "install", "--save-dev", "@minecraft/server", "esbuild"]
    ]


def test_init_handle_script_installs_utils_as_dep_and_others_as_dev_deps(
    tmp_path, monkeypatch
):
    _write_project_config(tmp_path, scriptapi=True)
    monkeypatch.chdir(tmp_path)
    cfg = config.Config()

    monkeypatch.setattr(lib.click, "confirm", lambda text, default=True: True)
    calls: list[object] = []
    monkeypatch.setattr(
        lib, "process_subcommand", lambda cmd, *a, **k: calls.append(cmd)
    )
    monkeypatch.setattr(
        shutil, "which", lambda name: "/usr/bin/npm" if name == "npm" else None
    )

    init_cmd.handle_script(
        cfg,
        "test",
        "test_proj",
        tmp_path / "dev_bp",
        tmp_path,
        vscode=False,
    )

    assert calls == [
        ["/usr/bin/npm", "install", "@starktma/minecraft-utils"],
        [
            "/usr/bin/npm",
            "install",
            "--save-dev",
            "@minecraft/server",
            "@minecraft/server-ui",
            "@minecraft/vanilla-data",
            "esbuild",
            "typescript",
        ],
    ]


def test_init_handle_script_skips_npm_when_all_declined(tmp_path, monkeypatch):
    _write_project_config(tmp_path, scriptapi=True)
    monkeypatch.chdir(tmp_path)
    cfg = config.Config()

    monkeypatch.setattr(lib.click, "confirm", lambda text, default=True: False)
    calls: list[object] = []
    monkeypatch.setattr(
        lib, "process_subcommand", lambda cmd, *a, **k: calls.append(cmd)
    )

    init_cmd.handle_script(
        cfg,
        "test",
        "test_proj",
        tmp_path / "dev_bp",
        tmp_path,
        vscode=False,
    )

    assert calls == []


# ---------------------------------------------------------------------------
# profile_cmd, loopback_cmd, core.compile_objects
# ---------------------------------------------------------------------------


def test_init_vscode_writes_workspace_in_project_dir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    launched: list[object] = []
    monkeypatch.setattr(
        os, "startfile", lambda p: launched.append(Path(p)), raising=False
    )
    monkeypatch.setattr(
        init_cmd, "process_subcommand", lambda cmd, *a, **k: launched.append(cmd)
    )

    result = CliRunner().invoke(init_cmd.init, ["myns", "myproj", "--vscode"])

    assert result.exit_code == 0, result.output
    workspace_file = tmp_path / "myproj" / "myproj.code-workspace"
    assert workspace_file.is_file()
    if sys.platform == "win32":
        assert launched == [workspace_file]
    else:
        assert len(launched) == 1
        assert str(workspace_file) in launched[0]


def test_profile_cmd_uses_argv_list_and_active_python(tmp_path, monkeypatch):
    _write_project_config(tmp_path, entry_point="scripts/my main.py")
    monkeypatch.chdir(tmp_path)

    calls: list[tuple[object, dict]] = []
    monkeypatch.setattr(
        shutil, "which", lambda name: "/usr/bin/py-spy" if name == "py-spy" else None
    )
    monkeypatch.setattr(
        profile_cmd, "process_subcommand", lambda cmd, *a, **k: calls.append((cmd, k))
    )

    result = CliRunner().invoke(profile_cmd.profile, [])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "output").is_dir()
    assert calls == [
        (
            [
                "py-spy",
                "record",
                "-o",
                str(Path("output", "anvil_trace.json")),
                "--format",
                "speedscope",
                "--",
                sys.executable,
                "scripts/my main.py",
            ],
            {"exit_on_error": True},
        )
    ]


def test_profile_cmd_fails_cleanly_when_pyspy_missing(tmp_path, monkeypatch):
    _write_project_config(tmp_path, entry_point="scripts/main.py")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(shutil, "which", lambda name: None)

    result = CliRunner().invoke(profile_cmd.profile, [])

    assert result.exit_code == 1
    assert "py-spy was not found on PATH" in result.output
    assert "mcanvil[profile]" in result.output


def test_loopback_cmd_guards_platform_and_supports_preview(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    result_linux = CliRunner().invoke(loopback_cmd.loopback, [])
    assert result_linux.exit_code == 1
    assert "[ERROR]:" in result_linux.output
    assert "only supported on Windows" in result_linux.output

    monkeypatch.setattr(sys, "platform", "win32")
    calls: list[tuple[object, dict]] = []
    opened: list[str] = []
    monkeypatch.setattr(
        loopback_cmd, "process_subcommand", lambda cmd, *a, **k: calls.append((cmd, k))
    )
    monkeypatch.setattr(
        loopback_cmd.webbrowser, "open", lambda url: opened.append(url) or True
    )

    result_release = CliRunner().invoke(loopback_cmd.loopback, [])
    assert result_release.exit_code == 0, result_release.output
    assert calls == [
        (
            [
                "CheckNetIsolation",
                "LoopbackExempt",
                "-a",
                "-n=Microsoft.MinecraftUWP_8wekyb3d8bbwe",
            ],
            {"exit_on_error": True},
        )
    ]
    assert opened == ["http://localhost:7003/"]

    calls.clear()
    opened.clear()
    result_preview = CliRunner().invoke(loopback_cmd.loopback, ["--preview"])
    assert result_preview.exit_code == 0, result_preview.output
    assert calls == [
        (
            [
                "CheckNetIsolation",
                "LoopbackExempt",
                "-a",
                "-n=Microsoft.MinecraftWindowsBeta_8wekyb3d8bbwe",
            ],
            {"exit_on_error": True},
        )
    ]
    assert opened == ["http://localhost:7003/"]


def test_compile_objects_script_bundle_uses_unquoted_argv(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["main.py"])
    monkeypatch.setattr(core, "extract_world_pack", lambda *a, **k: None)
    monkeypatch.setattr(core, "scriptapi", lambda *a, **k: None)
    monkeypatch.setattr(core, "ManifestBP", lambda: SimpleNamespace(queue=lambda: None))
    monkeypatch.setattr(core, "ManifestRP", lambda: SimpleNamespace(queue=lambda: None))

    calls: list[tuple[object, dict]] = []
    monkeypatch.setattr(
        core,
        "process_subcommand",
        lambda cmd, *a, **k: calls.append((cmd, k)),
    )

    cfg = config.AnvilConfig.from_dict(
        {
            "package": {
                "namespace": "test",
                "project_name": "test_proj",
                "company": "TestCo",
                "display_name": "Test Proj",
                "project_description": "desc",
                "behavior_description": "bp",
                "resource_description": "rp",
            },
            "features": {"scriptapi": True},
            "build": {
                "export_target": "local",
                "js_bundle_script": "node esbuild.js",
            },
        }
    )

    with config.override(cfg):
        core.compile_objects(core.ANVIL, no_compile=True)

    assert len(calls) == 1
    cmd, kwargs = calls[0]
    expected_outdir = (cfg.BP_PATH / "scripts").as_posix()
    assert cmd == ["node", "esbuild.js", f"--outdir={expected_outdir}"]
    assert '"' not in cmd[-1]
    assert kwargs.get("exit_on_error") is True


# ---------------------------------------------------------------------------
# init_cmd parent config & .gitignore, CLI exit codes & help, sounds, clear, zip-slip
# ---------------------------------------------------------------------------


def test_init_does_not_write_parent_config_or_stamp_gitignore(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(init_cmd.init, ["myns", "myproj"])
    assert result.exit_code == 0, result.output

    assert not (tmp_path / "anvilconfig.json").exists()
    assert (tmp_path / "myproj" / "anvilconfig.json").is_file()

    gitignore = (tmp_path / "myproj" / ".gitignore").read_text(encoding="utf-8")
    assert not gitignore.lstrip().startswith("//")
    assert "__pycache__/" in gitignore

    editorconfig = (tmp_path / "myproj" / ".editorconfig").read_text(encoding="utf-8")
    assert not editorconfig.lstrip().startswith("//")
    assert editorconfig == scaffold.editorconfig()


def test_init_does_not_stamp_any_config_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(lib.click, "confirm", lambda text, default=True: False)
    monkeypatch.setattr(os, "startfile", lambda p: None, raising=False)
    monkeypatch.setattr(init_cmd, "process_subcommand", lambda *a, **k: None)

    with config.override(_ADD_STAMP=True):
        result = CliRunner().invoke(
            init_cmd.init, ["myns", "myproj", "--scriptapi", "--vscode", "--workflow"]
        )

    assert result.exit_code == 0, result.output
    proj = tmp_path / "myproj"

    for rel_path in (
        ".gitignore",
        ".editorconfig",
        "package.json",
        "tsconfig.json",
        "esbuild.js",
        ".vscode/launch.json",
        "myproj.code-workspace",
        ".github/workflows/release.yml",
    ):
        text = (proj / rel_path).read_text(encoding="utf-8")
        assert "Generated with StarkTMA/Anvil" not in text, rel_path
        assert not text.lstrip().startswith("//"), rel_path

    for json_path in (
        "package.json",
        "tsconfig.json",
        ".vscode/launch.json",
        "myproj.code-workspace",
    ):
        parsed = orjson.loads((proj / json_path).read_bytes())
        assert isinstance(parsed, dict), json_path

    assert (proj / "esbuild.js").read_text(encoding="utf-8") == scaffold.esbuild_js()


def test_cli_help_texts_and_missing_project_exit_codes(tmp_path, monkeypatch):
    help_res = CliRunner().invoke(build_cmd.build, ["--help"])
    assert help_res.exit_code == 0
    assert "Compile only the JavaScript/TypeScript" in help_res.output
    assert "Skip archive steps (zip, mcaddon, mcworld)." in help_res.output
    assert "Skip compiling packs and assets." in help_res.output

    monkeypatch.chdir(tmp_path)
    for cmd_fn in (build_cmd.build, clear_cmd.clear, profile_cmd.profile):
        res = CliRunner().invoke(cmd_fn, [])
        assert res.exit_code == 1
        assert "[ERROR]:" in res.output

    # Missing entry_point in config also exits 1
    _write_project_config(tmp_path, entry_point="")
    for cmd_fn in (build_cmd.build, profile_cmd.profile):
        res = CliRunner().invoke(cmd_fn, [])
        assert res.exit_code == 1
        assert "No entry point" in res.output


def test_process_sounds_validation_downmix_cleanup_and_stderr(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    # Missing assets/sounds directory -> exit 1
    res_missing_dir = CliRunner().invoke(process_sounds.process_sounds, [])
    assert res_missing_dir.exit_code == 1
    assert "does not exist" in res_missing_dir.output

    # Missing ffmpeg -> exit 1
    sounds_dir = tmp_path / "assets" / "sounds"
    sounds_dir.mkdir(parents=True)
    monkeypatch.setattr(shutil, "which", lambda name: None)
    res_missing_ffmpeg = CliRunner().invoke(process_sounds.process_sounds, [])
    assert res_missing_ffmpeg.exit_code == 1
    assert "ffmpeg was not found" in res_missing_ffmpeg.output

    # Successful conversion removes original .wav and uses -ac 1 instead of pan=mono|c0=c0
    wav_file = sounds_dir / "hit.wav"
    wav_file.write_bytes(b"RIFF")
    ogg_file = sounds_dir / "hit.ogg"
    recorded_cmds: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        recorded_cmds.append(cmd)
        Path(cmd[-2]).write_bytes(b"OggS")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(
        shutil, "which", lambda name: "/usr/bin/ffmpeg" if name == "ffmpeg" else None
    )
    monkeypatch.setattr(subprocess, "run", fake_run)

    res_ok = CliRunner().invoke(process_sounds.process_sounds, input="y\n")
    assert res_ok.exit_code == 0, res_ok.output
    assert len(recorded_cmds) == 1
    cmd = recorded_cmds[0]
    assert "-ac" in cmd and cmd[cmd.index("-ac") + 1] == "1"
    assert not any("pan=mono|c0=c0" in part for part in cmd)
    assert ogg_file.is_file()
    assert not wav_file.exists()

    # Non-UTF-8 stderr bytes decode safely without crashing
    def fake_fail(cmd, **kwargs):
        raise subprocess.CalledProcessError(1, cmd, stderr=b"\xff\xfe bad")

    monkeypatch.setattr(subprocess, "run", fake_fail)
    msg = process_sounds.process_file(
        ogg_file, ogg_file, Path("hit.ogg"), -18.0, 32000, 0.0
    )
    assert msg.startswith("Error hit.ogg:")


def test_clear_cmd_includes_world_dir_and_handles_oserror(tmp_path, monkeypatch):
    _write_project_config(tmp_path)
    monkeypatch.chdir(tmp_path)
    cfg = config.Config()

    rp, bp = clear_cmd.get_project_dev_pack_paths(cfg)
    world = clear_cmd.get_project_dev_world_path(cfg)
    assert world is not None and world.name == "test_proj"

    for d in (rp, bp, world):
        d.mkdir(parents=True)
        (d / "marker.txt").write_text("x", encoding="utf-8")

    res = CliRunner().invoke(clear_cmd.clear, input="y\n")
    assert res.exit_code == 0, res.output
    assert not rp.exists() and not bp.exists() and not world.exists()

    # OSError during rmtree exits 1 with clean error
    rp.mkdir(parents=True)
    monkeypatch.setattr(
        shutil,
        "rmtree",
        lambda p: (_ for _ in ()).throw(PermissionError("locked")),
    )
    res_err = CliRunner().invoke(clear_cmd.clear, input="y\n")
    assert res_err.exit_code == 1
    assert "[ERROR]: Unable to delete" in res_err.output


def test_extract_world_pack_rejects_zip_slip_without_wiping_world(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(lib.AnvilArchive, "preset_name", None)
    (tmp_path / "world").mkdir()
    mcworld = tmp_path / "world" / "evil.mcworld"

    with config.override(
        NAMESPACE="test",
        PROJECT_NAME="evil_proj",
        _EXPORT_TARGET="local",
    ) as cfg:
        cfg._WORLD_PATH.mkdir(parents=True, exist_ok=True)
        existing = cfg._WORLD_PATH / "keep.txt"
        existing.write_text("safe", encoding="utf-8")

        for evil_entry in ("../escaped.txt", "/abs.txt", "C:drive.txt"):
            with zipfile.ZipFile(mcworld, "w") as zf:
                zf.writestr(evil_entry, "pwn")
            with pytest.raises(ValueError, match="Unsafe archive entry path"):
                core.extract_world_pack("evil")
            assert existing.is_file()
            assert not (tmp_path / "escaped.txt").exists()
