import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import orjson
import pytest
from click.testing import CliRunner

from anvil.api.core import core
from anvil.cli_commands import build_cmd
from anvil.lib import config, lib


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
