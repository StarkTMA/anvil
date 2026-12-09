"""Tests for export error reporting (core.py) and Fonts (font.py)."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import ImageFont

from anvil.api.core.core import ANVIL, addon_object_exception
from anvil.api.core.font import Fonts
from anvil.lib import config


def test_addon_object_exception_handles_missing_created_from_and_uses_identifier(
    capsys,
):
    fake_json_file = SimpleNamespace(identifier="test:my_block", _document={"a": 1})
    addon_object_exception(fake_json_file, ValueError("bad field"))
    err = capsys.readouterr().err
    assert "test:my_block" in err
    assert "Unavailable" in err
    assert "bad field" in err

    # Non-JsonFile object without _document or _created_from must not crash
    plain_obj = SimpleNamespace(name="default8")
    addon_object_exception(plain_obj, RuntimeError("export failed"))
    err2 = capsys.readouterr().err
    assert "default8" in err2
    assert "N/A" in err2
    assert "export failed" in err2


def test_fonts_rejects_non_positive_character_size():
    for size in (0, -16, 15):
        with pytest.raises(ValueError, match="positive multiple of 16"):
            Fonts("missing_font", character_size=size)


def test_fonts_cross_platform_fallback_whitespace_bbox_and_particles_dir(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    font_dir = tmp_path / "assets" / "textures" / "ui"
    font_dir.mkdir(parents=True)
    font_file = font_dir / "custom.ttf"
    font_file.write_bytes(b"placeholder")

    default_font = ImageFont.load_default()

    # Fake truetype: succeeds for our custom font, fails for arial.ttf/system fonts
    def _fake_truetype(path, size):
        if Path(path).resolve() == font_file.resolve():
            return default_font
        raise OSError(f"cannot open resource: {path}")

    monkeypatch.setattr(ImageFont, "truetype", _fake_truetype)

    # Also simulate a font whose getbbox() returns None on whitespace characters
    class _WhitespaceNullFont:
        def getbbox(self, ch):
            if ch.isspace():
                return None
            return default_font.getbbox(ch)

        def getlength(self, text):
            return default_font.getlength(text)

        def __getattr__(self, name):
            return getattr(default_font, name)

    with config.override(_EXPORT_TARGET="local") as cfg:
        f = Fonts("custom", character_size=16)
        # Exercises real _load_backup_font fallback to self.font when arial/system fonts fail
        f.font = _WhitespaceNullFont()
        monkeypatch.setattr(
            "anvil.api.core.font.ImageDraw.Draw",
            lambda img: SimpleNamespace(text=lambda *a, **k: None),
        )
        f.generate_font()
        assert f._font_image is not None
        assert f._font_image.size == (256, 256)

        f.generate_numbers_particle()
        assert f._particles_image is not None

        # queue() is idempotent
        before = len(ANVIL._objects_list)
        f.queue()
        f.queue()
        assert len(ANVIL._objects_list) == before + 1
        ANVIL._objects_list.pop()

        # __export__() creates missing assets/particles/ directory automatically
        assert not (tmp_path / "assets" / "particles").exists()
        f.__export__()
        assert (cfg.RP_PATH / "font" / "default8.png").exists()
        assert (tmp_path / "assets" / "particles" / "numbers.png").exists()
