"""Tests for cross-platform support, export_target, and config auto-upgrade."""

import sys
from pathlib import Path

import orjson
import pytest

from anvil.api.core.core import clean_old_dev
from anvil.cli_commands.clear_cmd import get_project_dev_pack_paths
from anvil.cli_commands.init_cmd import handle_configuration
from anvil.lib.config import (
    AnvilConfig,
    Config,
    ConfigExportTarget,
    ConfigOption,
    ConfigSection,
    load_project,
)
from anvil.lib.lib import PREVIEW_COM_MOJANG, RELEASE_COM_MOJANG


@pytest.fixture
def make_project(tmp_path, monkeypatch):
    """Factory fixture to create an anvilconfig.json in tmp_path."""

    def _create(export_target=None, preview=False, legacy=None, extra_sections=None):
        data = {
            "package": {
                "namespace": "test_ns",
                "project_name": "test_proj",
                "company": "TestCo",
                "display_name": "Test Project",
                "project_description": "desc",
                "behavior_description": "bp",
                "resource_description": "rp",
                "target": "world",
            },
            "manifest": {
                "release": "1.0.0",
                "rp_uuid": ["00000000-0000-0000-0000-000000000001"],
                "bp_uuid": ["00000000-0000-0000-0000-000000000002"],
                "pack_uuid": "00000000-0000-0000-0000-000000000003",
                "data_module_uuid": "00000000-0000-0000-0000-000000000004",
            },
            "features": {
                "scriptapi": False,
                "scriptui": False,
                "pbr": False,
                "random_seed": False,
                "preview": preview,
                "experimental": False,
            },
            "build": {
                "entry_point": "scripts/python/main.py",
                "minify": False,
                "add_stamp": True,
            },
            "anvil": {
                "last_check": "2099-01-01 00:00:00",
                "vanilla_version": "1.21.0",
            },
        }
        if export_target is not None:
            data["build"]["export_target"] = export_target
        if legacy:
            for section, entries in legacy.items():
                data.setdefault(section, {}).update(entries)
        if extra_sections:
            data.update(extra_sections)

        cfg_path = tmp_path / "anvilconfig.json"
        cfg_path.write_bytes(orjson.dumps(data, option=orjson.OPT_INDENT_2))
        monkeypatch.chdir(tmp_path)
        return tmp_path

    return _create


def test_windows_export_target_release(make_project, monkeypatch):
    make_project(export_target="release", preview=False)
    monkeypatch.setattr(sys, "platform", "win32")

    cfg = load_project()
    assert (
        cfg.RP_PATH
        == RELEASE_COM_MOJANG / "development_resource_packs" / "RP_test_proj"
    )
    assert (
        cfg.BP_PATH
        == RELEASE_COM_MOJANG / "development_behavior_packs" / "BP_test_proj"
    )
    assert cfg._EXPORT_TARGET == ConfigExportTarget.RELEASE


def test_windows_export_target_preview_independent_of_features_preview(
    make_project, monkeypatch
):
    make_project(export_target="preview", preview=False)
    monkeypatch.setattr(sys, "platform", "win32")

    cfg = load_project()
    assert cfg._PREVIEW is False
    assert (
        cfg.RP_PATH
        == PREVIEW_COM_MOJANG / "development_resource_packs" / "RP_test_proj"
    )
    assert (
        cfg.BP_PATH
        == PREVIEW_COM_MOJANG / "development_behavior_packs" / "BP_test_proj"
    )
    assert cfg._EXPORT_TARGET == ConfigExportTarget.PREVIEW


def test_windows_export_target_local_exports_to_output(make_project, monkeypatch):
    make_project(export_target="local", preview=True)
    monkeypatch.setattr(sys, "platform", "win32")

    cfg = load_project()
    expected_mojang = Path.cwd() / "output" / "com.mojang"
    assert (
        cfg.RP_PATH == expected_mojang / "development_resource_packs" / "RP_test_proj"
    )
    assert (
        cfg.BP_PATH == expected_mojang / "development_behavior_packs" / "BP_test_proj"
    )
    assert cfg._WORLD_PATH == expected_mojang / "minecraftWorlds" / "test_proj"
    assert cfg._EXPORT_TARGET == ConfigExportTarget.LOCAL


def test_export_target_refuses_paths_and_unknown_values(make_project, monkeypatch):
    make_project(export_target="D:/custom/com.mojang")
    monkeypatch.setattr(sys, "platform", "win32")

    with pytest.raises(ValueError, match="Invalid export target"):
        load_project()


def test_non_windows_falls_back_to_local_with_warning(
    make_project, monkeypatch, capsys
):
    make_project(export_target="preview", preview=True)
    monkeypatch.setattr(sys, "platform", "linux")

    cfg = load_project()
    out = capsys.readouterr().out
    expected_mojang = Path.cwd() / "output" / "com.mojang"
    assert "falling back to 'local'" in out
    assert (
        cfg.RP_PATH == expected_mojang / "development_resource_packs" / "RP_test_proj"
    )
    assert cfg._EXPORT_TARGET == ConfigExportTarget.LOCAL

    make_project(export_target="local", preview=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    capsys.readouterr()

    cfg2 = load_project()
    out2 = capsys.readouterr().out
    assert "falling back to 'local'" not in out2
    assert cfg2._EXPORT_TARGET == ConfigExportTarget.LOCAL


def test_auto_upgrade_legacy_config_and_prune_obsolete_keys(tmp_path, monkeypatch):
    legacy = {
        "package": {
            "namespace": "test_ns",
            "project_name": "test_proj",
            "company": "TestCo",
            "display_name": "Test Project",
            "project_description": "desc",
            "behavior_description": "bp",
            "resource_description": "rp",
            "target": "world",
            "removed_pkg_key": "stale",
        },
        "manifest": {
            "release": "1.0.0",
            "rp_uuid": ["00000000-0000-0000-0000-000000000001"],
            "bp_uuid": ["00000000-0000-0000-0000-000000000002"],
            "pack_uuid": "00000000-0000-0000-0000-000000000003",
            "data_module_uuid": "00000000-0000-0000-0000-000000000004",
        },
        "features": {
            "scriptapi": False,
            "scriptui": False,
            "pbr": False,
            "random_seed": False,
            "experimental": False,
        },
        "build": {
            "preview": True,
            "local_export": False,
            "entry_point": "scripts/python/main.py",
            "minify": False,
            "add_stamp": True,
            "obsolete_build_flag": 123,
        },
        "anvil": {
            "last_check": "2099-01-01 00:00:00",
            "vanilla_version": "1.21.0",
        },
        "custom_section": {"keep_me": True},
    }
    cfg_path = tmp_path / "anvilconfig.json"
    cfg_path.write_bytes(orjson.dumps(legacy))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "platform", "win32")

    cfg = load_project()
    assert cfg._PREVIEW is True
    assert cfg._EXPORT_TARGET == ConfigExportTarget.PREVIEW

    saved = orjson.loads(cfg_path.read_bytes())
    assert saved["features"]["preview"] is True
    assert "preview" not in saved["build"]
    assert "local_export" not in saved["build"]
    assert saved["build"]["export_target"] == "preview"
    assert "obsolete_build_flag" not in saved["build"]
    assert "removed_pkg_key" not in saved["package"]
    assert saved["custom_section"] == {"keep_me": True}

    legacy["build"]["local_export"] = True
    upgraded_local = AnvilConfig.from_dict(legacy)
    assert upgraded_local._EXPORT_TARGET == ConfigExportTarget.LOCAL


def test_init_sets_export_target_and_features_preview(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.chdir(tmp_path)
    cfg_win = handle_configuration("my_ns", "my_pack", "My Pack", False, False, False)
    assert cfg_win.get_option(ConfigSection.FEATURES, ConfigOption.PREVIEW) is False
    assert cfg_win.get_option(ConfigSection.BUILD, ConfigOption.STRICT_RULES) is True
    assert (
        cfg_win.get_option(ConfigSection.BUILD, ConfigOption.EXPORT_TARGET) == "release"
    )

    cfg_preview = handle_configuration(
        "my_ns", "my_pack", "My Pack", True, False, False
    )
    assert cfg_preview.get_option(ConfigSection.FEATURES, ConfigOption.PREVIEW) is True
    assert (
        cfg_preview.get_option(ConfigSection.BUILD, ConfigOption.EXPORT_TARGET)
        == "preview"
    )

    tmp_path_posix = tmp_path / "posix"
    tmp_path_posix.mkdir()
    monkeypatch.chdir(tmp_path_posix)
    monkeypatch.setattr(sys, "platform", "linux")
    cfg_posix = handle_configuration("my_ns", "my_pack", "My Pack", True, False, False)
    assert (
        cfg_posix.get_option(ConfigSection.BUILD, ConfigOption.EXPORT_TARGET) == "local"
    )


def test_clear_cmd_get_project_dev_pack_paths(make_project, monkeypatch):
    make_project(export_target="release", preview=False)
    monkeypatch.setattr(sys, "platform", "win32")
    cfg = Config()
    assert get_project_dev_pack_paths(cfg) == [
        RELEASE_COM_MOJANG / "development_resource_packs" / "RP_test_proj",
        RELEASE_COM_MOJANG / "development_behavior_packs" / "BP_test_proj",
    ]

    cfg.add_option(ConfigSection.BUILD, ConfigOption.EXPORT_TARGET, "local")
    expected_mojang = Path.cwd() / "output" / "com.mojang"
    assert get_project_dev_pack_paths(cfg) == [
        expected_mojang / "development_resource_packs" / "RP_test_proj",
        expected_mojang / "development_behavior_packs" / "BP_test_proj",
    ]

    cfg.add_option(ConfigSection.BUILD, ConfigOption.EXPORT_TARGET, "preview")
    monkeypatch.setattr(sys, "platform", "darwin")
    assert get_project_dev_pack_paths(cfg) == [
        expected_mojang / "development_resource_packs" / "RP_test_proj",
        expected_mojang / "development_behavior_packs" / "BP_test_proj",
    ]


def test_clean_old_dev_removes_configured_paths(make_project, tmp_path, monkeypatch):
    make_project(export_target="local")
    monkeypatch.setattr(sys, "platform", "win32")
    cfg = load_project()
    Path(cfg.RP_PATH).mkdir(parents=True, exist_ok=True)
    Path(cfg.BP_PATH).mkdir(parents=True, exist_ok=True)
    (
        tmp_path
        / "output"
        / "com.mojang"
        / "development_resource_packs"
        / "RP_test_proj"
        / "test.txt"
    ).write_text("rp content")
    (
        tmp_path
        / "output"
        / "com.mojang"
        / "development_behavior_packs"
        / "BP_test_proj"
        / "test.txt"
    ).write_text("bp content")

    assert Path(cfg.RP_PATH).is_dir()
    assert Path(cfg.BP_PATH).is_dir()

    clean_old_dev(cfg)

    assert not Path(cfg.RP_PATH).exists()
    assert not Path(cfg.BP_PATH).exists()
