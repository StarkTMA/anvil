"""Tests for anvil/lib/translator.py — CSV sync, .lang export, and safe_key."""

import csv
import json
from pathlib import Path

from anvil.lib import config
from anvil.lib.translator import LANGUAGES, AnvilTranslator


def test_languages_include_japanese_and_korean_and_no_auto_translate():
    assert "ja_JP" in LANGUAGES
    assert "ko_KR" in LANGUAGES
    assert not hasattr(AnvilTranslator, "auto_translate_all")
    assert not hasattr(AnvilTranslator, "_translate_pending_languages")


def test_safe_key_avoids_non_ascii_collisions_and_keeps_latin_keys():
    # Existing ASCII / Latin-accent behavior preserved
    assert AnvilTranslator.safe_key("Read Book") == "read_book"
    assert AnvilTranslator.safe_key("Sails & Spoils") == "sails_spoils"
    assert AnvilTranslator.safe_key("Captain's Log\\nDay 1") == "captain_s_log_day_1"
    assert AnvilTranslator.safe_key("Café Crème") == "cafe_creme"
    assert AnvilTranslator.safe_key("1st Mate") == "_1st_mate"

    # Pure non-ASCII and mixed non-ASCII strings produce unique, non-empty keys
    ja_key = AnvilTranslator.safe_key("日本語")
    ko_key = AnvilTranslator.safe_key("한국어")
    ru_key = AnvilTranslator.safe_key("Привет")
    assert ja_key and ko_key and ru_key
    assert len({ja_key, ko_key, ru_key}) == 3

    mixed_a = AnvilTranslator.safe_key("Item 🔥")
    mixed_b = AnvilTranslator.safe_key("Item 💧")
    assert mixed_a.startswith("item_")
    assert mixed_b.startswith("item_")
    assert mixed_a != mixed_b


def test_csv_sync_preserves_manual_entries_skips_blank_rows_and_avoids_spurious_rewrites(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    csv_path = tmp_path / "localization.csv"
    fieldnames = ["Key", *LANGUAGES]

    # Pre-seed CSV with a manual entry, a runtime entry, and blank rows
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerow({"Key": "", "en_US": "junk"})
        writer.writerow({"Key": "   ", "en_US": "junk2"})
        writer.writerow(
            {"Key": "manual.custom", "en_US": "Manual Title", "fr_FR": "Titre Manuel"}
        )
        writer.writerow(
            {"Key": "item.ruby.name", "en_US": "Ruby", "fr_FR": "Rubis"}
        )

    with config.override(_EXPORT_TARGET="local", _ADD_STAMP=False):
        tr = AnvilTranslator()
        tr.add_localization_entry("item.ruby.name", "Ruby")
        tr._sync_csv()

        # Blank rows dropped; manual entry and its translation preserved
        assert "" not in tr._entries["en_US"]
        assert "   " not in tr._entries["en_US"]
        assert tr._entries["en_US"]["manual.custom"] == "Manual Title"
        assert tr._entries["fr_FR"]["manual.custom"] == "Titre Manuel"
        assert tr._entries["fr_FR"]["item.ruby.name"] == "Rubis"

        # Second sync with identical entries must not rewrite the CSV
        write_calls = 0
        original_write = tr._write_csv

        def _spy_write():
            nonlocal write_calls
            write_calls += 1
            return original_write()

        monkeypatch.setattr(tr, "_write_csv", _spy_write)
        tr._sync_csv()
        assert write_calls == 0

        # Updating source value clears stale translation for that key only
        tr.add_localization_entry("item.ruby.name", "Crimson Ruby")
        tr._sync_csv()
        assert write_calls == 1
        assert tr._entries["fr_FR"]["item.ruby.name"] == ""
        assert tr._entries["fr_FR"]["manual.custom"] == "Titre Manuel"


def test_export_escapes_newlines_and_exports_partial_languages_with_fallback(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    csv_path = tmp_path / "localization.csv"
    fieldnames = ["Key", *LANGUAGES]

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        # Partially translated fr_FR (only item.sword.name translated) and full ja_JP missing pack keys
        writer.writerow(
            {
                "Key": "item.sword.name",
                "en_US": "Line 1\nLine 2",
                "fr_FR": "Ligne 1\r\nLigne 2",
                "ja_JP": "剣",
            }
        )
        writer.writerow({"Key": "item.empty_desc", "en_US": "", "fr_FR": ""})

    with config.override(
        _EXPORT_TARGET="local",
        _ADD_STAMP=False,
        DISPLAY_NAME="My Pack",
        RESOURCE_DESCRIPTION="RP Desc",
        BEHAVIOUR_DESCRIPTION="BP Desc",
        PROJECT_DESCRIPTION="World Desc",
    ) as cfg:
        tr = AnvilTranslator()
        tr.add_localization_entry("item.sword.name", "Line 1\nLine 2")
        tr.add_localization_entry("item.empty_desc", "")
        tr.__export__()

        rp_texts = cfg.RP_PATH / "texts"
        langs = json.loads((rp_texts / "languages.json").read_text(encoding="utf-8"))
        # en_US exported even with an empty entry; fr_FR & ja_JP exported; untouched de_DE skipped
        assert langs == ["en_US", "fr_FR", "ja_JP"]

        en_lines = (rp_texts / "en_US.lang").read_text(encoding="utf-8").splitlines()
        assert "item.sword.name=Line 1\\nLine 2" in en_lines
        assert "item.empty_desc=" in en_lines

        fr_lines = (rp_texts / "fr_FR.lang").read_text(encoding="utf-8").splitlines()
        assert "item.sword.name=Ligne 1\\nLigne 2" in fr_lines
        # Fallback to en_US in exported .lang, while CSV cell stays empty
        assert "pack.name=My Pack" in fr_lines

        with csv_path.open("r", newline="", encoding="utf-8") as f:
            rows = {row["Key"]: row for row in csv.DictReader(f)}
        assert rows["pack.name"]["fr_FR"] == ""
        assert rows["item.sword.name"]["ja_JP"] == "剣"
