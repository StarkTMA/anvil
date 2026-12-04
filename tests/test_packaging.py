"""Tests for release packaging: in-memory Marketplace art, safe zip writes, and the
`--no-brarchive` override."""

import base64
import io
import sys
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

import orjson
import pytest
import yaml
from click.testing import CliRunner
from PIL import Image

import anvil.api.core.core as core
from anvil.__version__ import __version__
from anvil.cli_commands import build_cmd
from anvil.lib import config, scaffold
from anvil.lib.lib import OUTPUT, AnvilArchive


def _marketing(root: Path, screenshots: int = 5) -> None:
    marketing = root / "marketing"
    marketing.mkdir()
    for name in ("keyart", "partner_art", "pack_icon"):
        Image.new("RGB", (64, 64), "red").save(marketing / f"{name}.png")
    for i in range(screenshots):
        Image.new("RGB", (64, 64), "blue").save(marketing / f"{i}.png")


# ---------------------------------------------------------------------------
# AnvilArchive.from_mapping
# ---------------------------------------------------------------------------


def test_from_mapping_writes_memory_entries(tmp_path):
    src = tmp_path / "pack"
    src.mkdir()
    (src / "manifest.json").write_text("{}")
    zip_path = tmp_path / "out.zip"

    AnvilArchive.from_mapping(
        zip_path,
        {src: PurePosixPath("Content", "pack")},
        {PurePosixPath("Store Art", "a.jpg"): b"jpeg"},
    )

    with zipfile.ZipFile(zip_path) as zf:
        assert set(zf.namelist()) == {"Content/pack/manifest.json", "Store Art/a.jpg"}
        assert zf.read("Store Art/a.jpg") == b"jpeg"
    assert not (tmp_path / "out.zip.part").exists()


def test_from_mapping_failure_leaves_no_archive(tmp_path):
    zip_path = tmp_path / "out.zip"
    zip_path.write_bytes(b"previous")

    with pytest.raises(FileNotFoundError):
        AnvilArchive.from_mapping(zip_path, {tmp_path / "missing.txt": PurePosixPath()})

    assert zip_path.read_bytes() == b"previous"
    assert not (tmp_path / "out.zip.part").exists()


# ---------------------------------------------------------------------------
# Marketplace art
# ---------------------------------------------------------------------------


def test_process_art_stays_in_memory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _marketing(tmp_path, screenshots=6)

    with config.override(_TARGET="addon", NAMESPACE="test_t", _EXPORT_TARGET="local"):
        art = core.process_art(config.CONFIG)

    names = {path.as_posix() for path in art}
    assert "Store Art/test_Thumbnail_0.jpg" in names
    assert "Store Art/test_packicon_0.jpg" in names
    assert "Store Art/test_screenshot_5.jpg" in names
    assert "Marketing Art/test_MarketingKeyArt.jpg" in names
    assert "Marketing Art/test_PartnerArt.jpg" in names
    assert not (tmp_path / OUTPUT / "Store Art").exists()
    assert not (tmp_path / OUTPUT / "Marketing Art").exists()

    thumbnail = art[PurePosixPath("Store Art", "test_Thumbnail_0.jpg")]
    with Image.open(io.BytesIO(thumbnail)) as img:
        assert img.format == "JPEG"
        assert img.size == (800, 450)


def _tag_png() -> str:
    """A tag that covers the top-left quarter in pure green, transparent elsewhere."""
    tag = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
    for x in range(2):
        for y in range(2):
            tag.putpixel((x, y), (0, 255, 0, 255))
    buffer = io.BytesIO()
    tag.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode()


@pytest.mark.parametrize("enabled", [False, True])
def test_addon_tag_layers_processed_keyart_only(tmp_path, monkeypatch, enabled):
    monkeypatch.chdir(tmp_path)
    _marketing(tmp_path)
    source = (tmp_path / "marketing" / "keyart.png").read_bytes()
    monkeypatch.setattr(core, "ADDON_TAG_BASE64", _tag_png())

    with config.override(
        _TARGET="addon", NAMESPACE="test_t", _EXPORT_TARGET="local", _ADDON_TAG=enabled
    ):
        art = core.process_art(config.CONFIG)

    for name, size in (
        ("Store Art/test_Thumbnail_0.jpg", (800, 450)),
        ("Marketing Art/test_MarketingKeyArt.jpg", (1920, 1080)),
    ):
        with Image.open(io.BytesIO(art[PurePosixPath(name)])) as img:
            assert img.size == size
            r, g, b = img.convert("RGB").getpixel((10, 10))
            assert (g > 200 and r < 60) is enabled
            r, g, b = img.convert("RGB").getpixel((size[0] - 10, size[1] - 10))
            assert r > 200 and g < 60
    with Image.open(
        io.BytesIO(art[PurePosixPath("Store Art/test_screenshot_0.jpg")])
    ) as img:
        r, g, b = img.convert("RGB").getpixel((10, 10))
        assert b > 200 and g < 60
    assert (tmp_path / "marketing" / "keyart.png").read_bytes() == source


def test_addon_tag_without_image_is_skipped(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(core, "ADDON_TAG_BASE64", "")
    with config.override(_ADDON_TAG=True):
        assert core.addon_tag(config.CONFIG) is None


@pytest.mark.parametrize(
    ("option", "flag"),
    [
        ("_MCADDON", "--mcaddon"),
        ("_MCWORLD", "--mcworld"),
        ("_ZIP", "--zip"),
        ("_TECH_NOTES", "--tech-notes"),
    ],
)
@pytest.mark.parametrize("source", ["config", "flag", "neither"])
def test_compile_packages_from_config_or_flag(monkeypatch, option, flag, source):
    calls = []
    monkeypatch.setattr(core, "compile_objects", lambda *a, **k: None)
    monkeypatch.setattr(core, "mcaddon_core", lambda c: calls.append("--mcaddon"))
    monkeypatch.setattr(core, "mcworld_core", lambda c: calls.append("--mcworld"))
    monkeypatch.setattr(core, "package_zip_core", lambda *a: calls.append("--zip"))
    monkeypatch.setattr(sys, "argv", ["main.py"] + ([flag] if source == "flag" else []))

    with config.override(**{option: source == "config"}):
        report = config.CONFIG.Report
        monkeypatch.setattr(
            report, "generate_report", lambda: calls.append("--tech-notes")
        )
        core.ANVIL.compile()

    assert calls == ([] if source == "neither" else [flag])


def test_process_art_world_writes_world_icon(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _marketing(tmp_path)

    with config.override(_TARGET="world", _EXPORT_TARGET="local"):
        core.process_art(config.CONFIG)
        assert (config.CONFIG._WORLD_PATH / "world_icon.jpeg").exists()


def test_process_art_without_zip_renders_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert core.process_art(config.CONFIG, zip=False) == {}


def test_process_art_missing_screenshot_raises(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _marketing(tmp_path, screenshots=3)

    with pytest.raises(FileNotFoundError, match="3.png, 4.png"):
        core.process_art(config.CONFIG)
    assert not (tmp_path / OUTPUT).exists()


def test_process_art_lists_every_missing_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "marketing").mkdir()
    Image.new("RGB", (64, 64)).save(tmp_path / "marketing" / "0.png")

    with config.override(_OVERLAY=True):
        with pytest.raises(core.MarketingArtError) as error:
            core.process_art(config.CONFIG)

    message = str(error.value)
    assert str((tmp_path / "marketing").resolve()) in message
    for name in (
        "keyart.png",
        "overlay.png",
        "1.png, 2.png, 3.png, 4.png",
        "partner_art.png",
        "pack_icon.png",
    ):
        assert f"  - {name}:" in message
    assert "0.png:" not in message.replace("0.png to", "")
    assert "build without --zip" in message


def test_process_art_reports_overlay_size_mismatch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _marketing(tmp_path)
    Image.new("RGBA", (32, 32)).save(tmp_path / "marketing" / "overlay.png")

    with config.override(_OVERLAY=True):
        with pytest.raises(core.MarketingArtError) as error:
            core.process_art(config.CONFIG)

    assert "  - overlay.png: is 32x32" in str(error.value)
    assert "keyart.png (64x64)" in str(error.value)


def test_process_art_applies_overlay_and_tag_in_order(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _marketing(tmp_path)
    # A full-size blue overlay, then the green tag on the top-left quarter.
    Image.new("RGBA", (64, 64), (0, 0, 255, 255)).save(
        tmp_path / "marketing" / "overlay.png"
    )
    monkeypatch.setattr(core, "ADDON_TAG_BASE64", _tag_png())

    with config.override(
        _TARGET="addon",
        NAMESPACE="test_t",
        _EXPORT_TARGET="local",
        _OVERLAY=True,
        _ADDON_TAG=True,
    ):
        art = core.process_art(config.CONFIG)

    with Image.open(
        io.BytesIO(art[PurePosixPath("Store Art/test_Thumbnail_0.jpg")])
    ) as img:
        rgb = img.convert("RGB")
        r, g, b = rgb.getpixel((10, 10))
        assert g > 200 and b < 60
        r, g, b = rgb.getpixel((790, 440))
        assert b > 200 and r < 60


def test_package_zip_core_exits_cleanly_on_missing_art(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    with config.override(_TARGET="addon", NAMESPACE="test_t", _EXPORT_TARGET="local"):
        with pytest.raises(SystemExit) as exit_info:
            core.package_zip_core(config.CONFIG)

    assert exit_info.value.code == 1
    assert "[ERROR]: Cannot build the Marketplace zip" in capsys.readouterr().err
    assert not (tmp_path / OUTPUT / "test.zip").exists()


def test_package_zip_core_puts_art_and_packs_in_zip(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _marketing(tmp_path)

    with config.override(_TARGET="addon", NAMESPACE="test_t", _EXPORT_TARGET="local"):
        for pack in (config.CONFIG.RP_PATH, config.CONFIG.BP_PATH):
            pack.mkdir(parents=True)
            (pack / "manifest.json").write_text("{}")
        core.package_zip_core(config.CONFIG)

    zip_path = tmp_path / OUTPUT / "test.zip"
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
    initials = config.CONFIG._PASCAL_PROJECT_NAME
    assert f"Content/resource_packs/RP_{initials}/manifest.json" in names
    assert f"Content/behavior_packs/BP_{initials}/manifest.json" in names
    assert "Store Art/test_Thumbnail_0.jpg" in names
    assert "Marketing Art/test_PartnerArt.jpg" in names
    assert sorted(p.name for p in (tmp_path / OUTPUT).iterdir()) == [
        "com.mojang",
        "test.zip",
    ]


# ---------------------------------------------------------------------------
# World presets
# ---------------------------------------------------------------------------


def _preset(root: Path, folder: str = "", icon: bool = False) -> Path:
    preset = root / "world" / "test.mcworld"
    preset.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(preset, "w") as zf:
        zf.writestr(f"{folder}level.dat", b"preset-level")
        zf.writestr(f"{folder}levelname.txt", b"Preset")
        zf.writestr(f"{folder}db/CURRENT", b"preset-db")
        zf.writestr(f"{folder}manifest.json", b"old-manifest")
        zf.writestr(f"{folder}behavior_packs/old/manifest.json", b"old-pack")
        if icon:
            zf.writestr(f"{folder}world_icon.jpeg", b"preset-icon")
    return preset


def _world_build(world: Path, level: bool = False) -> None:
    """The files a world build writes to the development world."""
    (world / "texts").mkdir(parents=True)
    (world / "texts" / "en_US.lang").write_text("pack.name=Test")
    for name in (
        "manifest.json",
        "world_behavior_packs.json",
        "world_resource_packs.json",
    ):
        (world / name).write_text("generated")
    if level:
        (world / "level.dat").write_bytes(b"dev-level")
        (world / "levelname.txt").write_text("Dev")
        (world / "db").mkdir()
        (world / "db" / "CURRENT").write_bytes(b"dev-db")


def _packs() -> None:
    for pack in (config.CONFIG.RP_PATH, config.CONFIG.BP_PATH):
        pack.mkdir(parents=True)
        (pack / "manifest.json").write_text("{}")


@pytest.mark.parametrize("folder", ["", "Exported World/"])
def test_mcworld_uses_world_preset(tmp_path, monkeypatch, folder):
    monkeypatch.chdir(tmp_path)
    _preset(tmp_path, folder)

    with config.override(_TARGET="world", _EXPORT_TARGET="local"):
        _packs()
        _world_build(config.CONFIG._WORLD_PATH, level=True)
        (config.CONFIG._WORLD_PATH / "world_icon.jpeg").write_bytes(b"built-icon")
        AnvilArchive.mcworld()

    with zipfile.ZipFile(tmp_path / OUTPUT / "test.mcworld") as zf:
        names = set(zf.namelist())
        assert zf.read("level.dat") == b"preset-level"
        assert zf.read("db/CURRENT") == b"preset-db"
        assert zf.read("manifest.json") == b"generated"
        assert zf.read("world_icon.jpeg") == b"built-icon"
    assert "texts/en_US.lang" in names
    assert "behavior_packs/BP_test/manifest.json" in names
    assert not any("old" in name for name in names)


def test_extract_world_names_the_preset(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    preset = _preset(tmp_path)
    preset.rename(tmp_path / "world" / "fresh_copy.mcworld")
    monkeypatch.setattr(AnvilArchive, "preset_name", None)

    with config.override(_TARGET="world", _EXPORT_TARGET="local"):
        core.extract_world_pack("fresh_copy")
        assert (config.CONFIG._WORLD_PATH / "level.dat").read_bytes() == b"preset-level"
        assert AnvilArchive.world_preset() == Path("world", "fresh_copy.mcworld")


def test_mcworld_uses_preset_icon_when_none_was_built(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _preset(tmp_path, icon=True)

    with config.override(_TARGET="world", _EXPORT_TARGET="local"):
        _packs()
        _world_build(config.CONFIG._WORLD_PATH)
        AnvilArchive.mcworld()

    with zipfile.ZipFile(tmp_path / OUTPUT / "test.mcworld") as zf:
        assert zf.read("world_icon.jpeg") == b"preset-icon"


def test_mcworld_never_packages_development_world(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with config.override(_TARGET="world", _EXPORT_TARGET="local"):
        _packs()
        _world_build(config.CONFIG._WORLD_PATH, level=True)
        (config.CONFIG._WORLD_PATH / "world_icon.jpeg").write_bytes(b"built-icon")
        with pytest.raises(FileNotFoundError, match="world/test.mcworld"):
            AnvilArchive.mcworld()
    assert not (tmp_path / OUTPUT / "test.mcworld").exists()


def test_mcworld_without_any_world_explains(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with config.override(_TARGET="world", _EXPORT_TARGET="local"):
        _packs()
        _world_build(config.CONFIG._WORLD_PATH)
        with pytest.raises(FileNotFoundError, match="world/test.mcworld"):
            AnvilArchive.mcworld()
    assert not (tmp_path / OUTPUT / "test.mcworld").exists()


def test_world_preset_without_level_dat_raises(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "world").mkdir()
    with zipfile.ZipFile(tmp_path / "world" / "test.mcworld", "w") as zf:
        zf.writestr("levelname.txt", b"x")

    with config.override(_TARGET="world", _EXPORT_TARGET="local"):
        with pytest.raises(ValueError, match="level.dat"):
            AnvilArchive.world_content(PurePosixPath())


def test_zip_skipped_for_world_without_preset(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _marketing(tmp_path)

    with config.override(_TARGET="world", _EXPORT_TARGET="local"):
        _packs()
        _world_build(config.CONFIG._WORLD_PATH, level=True)
        core.package_zip_core(config.CONFIG)

    assert not (tmp_path / OUTPUT / "test.zip").exists()


@pytest.mark.parametrize("target", ["addon", "world"])
def test_zip_skipped_in_brarchive_build(tmp_path, monkeypatch, target):
    monkeypatch.chdir(tmp_path)
    _marketing(tmp_path)
    _preset(tmp_path)

    with config.override(
        _TARGET=target, NAMESPACE="test_t", _EXPORT_TARGET="local", _BRARCHIVE=True
    ):
        _packs()
        _world_build(config.CONFIG._WORLD_PATH)
        core.package_zip_core(config.CONFIG)

    assert not (tmp_path / OUTPUT / "test.zip").exists()


def test_marketplace_zip_leaves_out_brarchives(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with config.override(_TARGET="addon", NAMESPACE="test_t", _EXPORT_TARGET="local"):
        _packs()
        stale = config.CONFIG.RP_PATH / "__brarchive" / "textures.brarchive"
        stale.parent.mkdir()
        stale.write_bytes(b"stale")
        AnvilArchive.marketplace_zip()

    with zipfile.ZipFile(tmp_path / OUTPUT / "test.zip") as zf:
        assert not any("__brarchive" in name for name in zf.namelist())


@pytest.mark.parametrize("random_seed", [False, True])
def test_marketplace_zip_includes_world_preset(tmp_path, monkeypatch, random_seed):
    monkeypatch.chdir(tmp_path)
    _preset(tmp_path)

    with config.override(
        _TARGET="world", _EXPORT_TARGET="local", _RANDOM_SEED=random_seed
    ):
        _packs()
        _world_build(config.CONFIG._WORLD_PATH)
        (config.CONFIG._WORLD_PATH / "world_icon.jpeg").write_bytes(b"built-icon")
        AnvilArchive.marketplace_zip({PurePosixPath("Store Art", "a.jpg"): b"art"})

    with zipfile.ZipFile(tmp_path / OUTPUT / "test.zip") as zf:
        names = set(zf.namelist())
        assert zf.read("Content/world_template/level.dat") == b"preset-level"
    assert "Content/world_template/manifest.json" in names
    assert "Content/world_template/texts/en_US.lang" in names
    assert "Store Art/a.jpg" in names
    assert ("Content/world_template/db/CURRENT" in names) is not random_seed


# ---------------------------------------------------------------------------
# --no-brarchive
# ---------------------------------------------------------------------------


@pytest.fixture
def brarchive_project(tmp_path, monkeypatch):
    data = {
        "package": {
            "namespace": "test",
            "project_name": "test",
            "company": "test",
            "display_name": "Test",
            "project_description": "Test",
            "behavior_description": "Test",
            "resource_description": "Test",
        },
        "features": {"scriptapi": False},
        "build": {
            "brarchive": True,
            "minify": False,
            "export_target": "local",
            "entry_point": "main.py",
        },
        "anvil": {"last_check": datetime.now().strftime("%Y-%m-%d %H:%M:%S")},
    }
    (tmp_path / "anvilconfig.json").write_bytes(orjson.dumps(data))
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_load_project_honours_brarchive_config(brarchive_project, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["main.py"])
    loaded = config.load_project()
    assert loaded._BRARCHIVE is True
    assert loaded._MINIFY is True


def test_load_project_no_brarchive_overrides_config(brarchive_project, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["main.py", "--no-brarchive", "--zip"])
    loaded = config.load_project()
    assert loaded._BRARCHIVE is False
    assert loaded._MINIFY is False


def test_build_forwards_no_brarchive(brarchive_project, monkeypatch):
    calls = []
    monkeypatch.setattr(
        build_cmd, "process_subcommand", lambda cmd, *a, **k: calls.append(cmd)
    )

    result = CliRunner().invoke(build_cmd.build, ["--no-brarchive", "--zip"])

    assert result.exit_code == 0, result.output
    assert calls and "--no-brarchive" in calls[0] and "--zip" in calls[0]
    assert "--minify" not in calls[0]


def test_build_rejects_both_brarchive_flags(brarchive_project, monkeypatch):
    monkeypatch.setattr(build_cmd, "process_subcommand", lambda *a, **k: None)

    result = CliRunner().invoke(build_cmd.build, ["--brarchive", "--no-brarchive"])

    assert result.exit_code != 0
    assert "cannot be used together" in result.output


# ---------------------------------------------------------------------------
# Release workflow
# ---------------------------------------------------------------------------


def _workflows() -> dict[str, dict]:
    files = scaffold.github_workflows("test_project")
    return {path.as_posix(): yaml.safe_load(text) for path, text in files.items()}


def test_workflows_are_split_into_focused_files():
    files = _workflows()
    assert set(files) == {
        ".github/workflows/release.yml",
        ".github/workflows/anvil-version.yml",
        ".github/workflows/anvil-package.yml",
        ".github/workflows/anvil-marketplace-zip.yml",
        ".github/workflows/anvil-publish.yml",
        ".github/actions/anvil-setup/action.yml",
    }

    release = files[".github/workflows/release.yml"]
    assert release["name"] == "Release test_project"
    jobs = release["jobs"]
    assert jobs["version"]["uses"] == "./.github/workflows/anvil-version.yml"
    assert jobs["package"]["uses"] == "./.github/workflows/anvil-package.yml"
    assert (
        jobs["marketplace_zip"]["uses"]
        == "./.github/workflows/anvil-marketplace-zip.yml"
    )
    assert jobs["publish"]["uses"] == "./.github/workflows/anvil-publish.yml"
    # The package and the zip build side by side; publishing needs only the package.
    assert jobs["package"]["needs"] == "version"
    assert jobs["marketplace_zip"]["needs"] == "version"
    assert "needs.package.result == 'success'" in jobs["publish"]["if"]
    assert "marketplace_zip" not in jobs["publish"]["if"]
    assert jobs["publish"]["permissions"] == {"contents": "write"}
    assert release["permissions"] == {"contents": "read"}

    for name in (
        "anvil-version",
        "anvil-package",
        "anvil-marketplace-zip",
        "anvil-publish",
    ):
        # PyYAML reads the `on` key as True.
        assert "workflow_call" in files[f".github/workflows/{name}.yml"][True]


def test_package_workflow_builds_brarchive_package():
    text = scaffold.github_workflows("p")[
        PurePosixPath(".github/workflows/anvil-package.yml")
    ]
    assert "anvil build --brarchive --mcaddon --tech-notes" in text
    assert "anvil build --brarchive --mcworld --tech-notes" in text
    assert "--zip" not in text
    assert "continue-on-error" not in text
    assert "./.github/actions/anvil-setup" in text


def test_marketplace_zip_workflow_never_fails_the_release():
    files = _workflows()
    steps = files[".github/workflows/anvil-marketplace-zip.yml"]["jobs"]["zip"]["steps"]
    build = next(step for step in steps if step.get("id") == "build")
    assert build["run"] == "anvil build --no-brarchive --zip"
    assert build["continue-on-error"] is True
    collect = next(step for step in steps if step.get("id") == "collect")
    for status in ("built", "skipped", "failed"):
        assert f"status={status}" in collect["run"]


def test_publish_workflow_reports_missing_zip():
    text = scaffold.github_workflows("p")[
        PurePosixPath(".github/workflows/anvil-publish.yml")
    ]
    assert "pattern: release-*" in text
    assert "::warning::" in text and "::notice::" in text
    assert 'newline="\\n"' in text
    assert "softprops/action-gh-release@v2" in text


def test_setup_action_installs_recorded_anvil_version():
    text = scaffold.github_workflows("p")[
        PurePosixPath(".github/actions/anvil-setup/action.yml")
    ]
    assert '"mcanvil==$ANVIL_VERSION"' in text
    assert '.get("anvil_version")' in text
    assert f'or "{__version__}"' in text
    assert '["export_target"] = "local"' in text


def test_write_github_workflows(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    scaffold.write_github_workflows("test_project")
    for path, text in scaffold.github_workflows("test_project").items():
        assert (tmp_path / path).read_text(encoding="utf-8") == text
