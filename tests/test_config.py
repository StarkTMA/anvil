"""Tests for anvil/lib/config.py — Config CRUD operations."""

import sys

import orjson
import pytest

from anvil.lib.config import (
    AnvilConfig,
    Config,
    ConfigExportTarget,
    ConfigOption,
    ConfigPackageTarget,
    ConfigSection,
    validate_namespace_project_name,
)


@pytest.fixture
def config_file(tmp_path):
    """Create a minimal anvilconfig.json and chdir to tmp_path."""
    data = {
        "package": {
            "namespace": "test",
            "project_name": "test_proj",
            "company": "TestCo",
            "display_name": "Test Project",
            "project_description": "desc",
            "behavior_description": "bp",
            "resource_description": "rp",
        }
    }
    cfg = tmp_path / "anvilconfig.json"
    cfg.write_bytes(orjson.dumps(data))
    return tmp_path


def test_config_loads(config_file, monkeypatch):
    monkeypatch.chdir(config_file)
    cfg = Config()
    assert cfg.has_section(ConfigSection.PACKAGE)


def test_config_has_section_false(config_file, monkeypatch):
    monkeypatch.chdir(config_file)
    cfg = Config()
    assert not cfg.has_section("nonexistent_section")


def test_config_add_and_get_option(config_file, monkeypatch):
    monkeypatch.chdir(config_file)
    cfg = Config()
    cfg.add_option("package", "custom_key", "hello")
    assert cfg.has_option("package", "custom_key")
    assert cfg.get_option("package", "custom_key") == "hello"


def test_config_add_section(config_file, monkeypatch):
    monkeypatch.chdir(config_file)
    cfg = Config()
    cfg.add_section("new_section")
    assert cfg.has_section("new_section")


def test_config_add_option_creates_section(config_file, monkeypatch):
    monkeypatch.chdir(config_file)
    cfg = Config()
    cfg.add_option("brand_new", "key", 42)
    assert cfg.has_section("brand_new")
    assert cfg.get_option("brand_new", "key") == 42


def test_config_save_persists(config_file, monkeypatch):
    monkeypatch.chdir(config_file)
    cfg = Config()
    cfg.add_option("package", "persisted", True)
    # Reload from disk
    cfg2 = Config()
    assert cfg2.get_option("package", "persisted") is True


def test_config_option_types(config_file, monkeypatch):
    monkeypatch.chdir(config_file)
    cfg = Config()
    cfg.add_option("test_types", "an_int", 99)
    cfg.add_option("test_types", "a_float", 3.14)
    cfg.add_option("test_types", "a_bool", False)
    cfg.add_option("test_types", "a_list", ["a", "b"])
    assert cfg.get_option("test_types", "an_int") == 99
    assert cfg.get_option("test_types", "a_float") == pytest.approx(3.14)
    assert cfg.get_option("test_types", "a_bool") is False
    assert cfg.get_option("test_types", "a_list") == ["a", "b"]


def test_config_missing_raises(tmp_path, monkeypatch):
    """Config without allow_missing=True should exit(1) if no anvilconfig.json."""
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        Config()


def test_config_allow_missing(tmp_path, monkeypatch):
    """Config(allow_missing=True) should not raise even with no anvilconfig.json."""
    monkeypatch.chdir(tmp_path)
    cfg = Config(allow_missing=True)
    assert not cfg.has_section("anything")


def test_config_package_target_enum():
    assert ConfigPackageTarget.WORLD == "world"
    assert ConfigPackageTarget.ADDON == "addon"
    assert "world" in list(ConfigPackageTarget)
    assert "addon" in list(ConfigPackageTarget)


def test_config_export_target_option(config_file, monkeypatch):
    monkeypatch.chdir(config_file)
    cfg = Config()
    cfg.add_option(ConfigSection.BUILD, ConfigOption.EXPORT_TARGET, "local")
    assert cfg.has_option(ConfigSection.BUILD, ConfigOption.EXPORT_TARGET)
    assert cfg.get_option(ConfigSection.BUILD, ConfigOption.EXPORT_TARGET) == "local"


# ---------------------------------------------------------------------------
# validate_namespace_project_name
# ---------------------------------------------------------------------------


class TestValidateNamespace:
    def test_valid(self):
        validate_namespace_project_name("stark", "my_project")

    def test_reserved_minecraft(self):
        with pytest.raises(ValueError, match="cannot be 'minecraft'"):
            validate_namespace_project_name("minecraft", "test")

    def test_namespace_too_long(self):
        with pytest.raises(ValueError, match="1 to 8"):
            validate_namespace_project_name("verylongnamespace", "test")

    def test_project_name_too_long(self):
        with pytest.raises(ValueError, match="1 to 16"):
            validate_namespace_project_name("stark", "a_very_long_project_name_here")

    def test_addon_valid_suffix(self):
        # project_name="my_project" -> initials="MP" -> namespace must end with "_mp"
        validate_namespace_project_name("stark_mp", "my_project", is_addon=True)

    def test_addon_wrong_suffix(self):
        with pytest.raises(ValueError, match="initials"):
            validate_namespace_project_name("stark", "my_project", is_addon=True)

    def test_namespace_characters(self):
        with pytest.raises(ValueError, match="1 to 8"):
            validate_namespace_project_name("Stark-1", "test")

    def test_project_name_characters(self):
        with pytest.raises(ValueError, match="1 to 16"):
            validate_namespace_project_name("stark", "my project")


def test_config_has_option_missing_section_returns_false(config_file, monkeypatch):
    monkeypatch.chdir(config_file)
    cfg = Config()
    assert cfg.has_option("nonexistent_section", "any_option") is False


@pytest.mark.parametrize(
    "valid_release",
    ["0.1.0", "1.2.3", "1.2.3-alpha.1", "1.2.3+build.42", "2.0.0-rc.1+2026"],
)
def test_anvil_config_accepts_valid_semver_release(valid_release):
    data = {
        "package": {
            "namespace": "test",
            "project_name": "test_proj",
            "company": "TestCo",
            "display_name": "Test Project",
            "project_description": "desc",
            "behavior_description": "bp",
            "resource_description": "rp",
        },
        "manifest": {"release": valid_release},
    }
    cfg = AnvilConfig.from_dict(data)
    assert cfg._RELEASE == valid_release


def test_world_manifests_parse_semver_prerelease(tmp_path, monkeypatch):
    import json

    from anvil.api.core.core import manifests
    from anvil.lib import config

    monkeypatch.chdir(tmp_path)
    with config.override(
        _RELEASE="1.2.3-beta.1+42", _EXPORT_TARGET="local", _ADD_STAMP=False
    ) as cfg:
        manifests()
        manifest = json.loads(
            (cfg._WORLD_PATH / "manifest.json").read_text(encoding="utf-8")
        )
        assert manifest["header"]["version"] == [1, 2, 3]
        assert manifest["modules"][0]["version"] == [1, 2, 3]


@pytest.mark.parametrize(
    "bad_release",
    [
        "1",
        "1.2",
        "a.b.c",
        "-1.0.0",
        "1.2.3.4",
        "01.0.0",
        "1.0.0-01",
        "v1.0.0",
        "1.0.0-",
        "1.0.0+",
        "",
    ],
)
def test_anvil_config_rejects_invalid_release_version(bad_release):
    data = {
        "package": {
            "namespace": "test",
            "project_name": "test_proj",
            "company": "TestCo",
            "display_name": "Test Project",
            "project_description": "desc",
            "behavior_description": "bp",
            "resource_description": "rp",
        },
        "manifest": {"release": bad_release},
    }
    with pytest.raises(ValueError, match="Invalid release version"):
        AnvilConfig.from_dict(data)


def test_anvil_config_from_dict_is_silent_on_non_windows(monkeypatch, capsys):
    monkeypatch.setattr(sys, "platform", "linux")
    data = {
        "package": {
            "namespace": "test",
            "project_name": "test_proj",
            "company": "TestCo",
            "display_name": "Test Project",
            "project_description": "desc",
            "behavior_description": "bp",
            "resource_description": "rp",
        },
        "build": {"export_target": "preview"},
    }
    cfg = AnvilConfig.from_dict(data)
    assert cfg._EXPORT_TARGET == ConfigExportTarget.LOCAL
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""
