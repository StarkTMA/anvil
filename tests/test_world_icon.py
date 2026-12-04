import pytest
from PIL import Image

import anvil.api.core.core as core
from anvil.lib import config


def test_pack_art_compiles_world_icon(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    # Create marketing directory
    marketing_dir = tmp_path / "marketing"
    marketing_dir.mkdir()

    # Create keyart.png
    keyart_img = Image.new("RGB", (100, 100), color="red")
    keyart_img.save(marketing_dir / "keyart.png")

    # Call pack_art
    with config.override(_TARGET="world", _EXPORT_TARGET="local"):
        core.pack_art()
        world_icon_path = config.CONFIG._WORLD_PATH / "world_icon.jpeg"

    # Check that world_icon.jpeg was created in the world path
    assert world_icon_path.exists()

    # Verify that the image can be opened and is resized
    with Image.open(world_icon_path) as img:
        assert img.size == (800, 450)


def test_pack_art_compiles_world_icon_with_overlay(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    marketing_dir = tmp_path / "marketing"
    marketing_dir.mkdir()
    Image.new("RGB", (100, 100), color="blue").save(marketing_dir / "keyart.png")
    Image.new("RGBA", (100, 100), color=(0, 255, 0, 255)).save(
        marketing_dir / "overlay.png"
    )

    with config.override(_TARGET="world", _EXPORT_TARGET="local", _OVERLAY=True):
        core.pack_art()
        world_icon_path = config.CONFIG._WORLD_PATH / "world_icon.jpeg"

    with Image.open(world_icon_path) as img:
        assert img.size == (800, 450)
        r, g, b = img.convert("RGB").getpixel((400, 225))
        assert g > 200 and b < 60


def test_pack_art_overlay_must_match_keyart_size(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    marketing_dir = tmp_path / "marketing"
    marketing_dir.mkdir()
    Image.new("RGB", (100, 100)).save(marketing_dir / "keyart.png")
    Image.new("RGBA", (50, 50)).save(marketing_dir / "overlay.png")

    with config.override(_TARGET="world", _EXPORT_TARGET="local", _OVERLAY=True):
        with pytest.raises(core.MarketingArtError, match="50x50.*100x100"):
            core.pack_art()


def test_pack_art_ignores_old_overlay_name(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    marketing_dir = tmp_path / "marketing"
    marketing_dir.mkdir()
    Image.new("RGB", (100, 100)).save(marketing_dir / "keyart.png")
    Image.new("RGBA", (100, 100)).save(marketing_dir / "keyart_overlay.png")

    with config.override(_TARGET="world", _EXPORT_TARGET="local", _OVERLAY=True):
        with pytest.raises(core.MarketingArtError, match="overlay.png does not exist"):
            core.pack_art()
