import csv
import hashlib
import re
import unicodedata
from pathlib import Path

import click

from anvil.lib.config import CONFIG
from anvil.lib.lib import AnvilIO

LANGUAGES = (
    "en_US",
    "en_GB",
    "de_DE",
    "es_ES",
    "es_MX",
    "fr_FR",
    "fr_CA",
    "it_IT",
    "ja_JP",
    "ko_KR",
    "pt_BR",
    "pt_PT",
    "ru_RU",
    "zh_CN",
    "zh_TW",
    "nl_NL",
    "bg_BG",
    "cs_CZ",
    "da_DK",
    "el_GR",
    "fi_FI",
    "hu_HU",
    "id_ID",
    "nb_NO",
    "pl_PL",
    "sk_SK",
    "sv_SE",
    "tr_TR",
    "uk_UA",
)
"""The languages Minecraft can show, in the order their `.lang` files are listed."""


class AnvilTranslator:
    _instance = None

    PACK_PREFIX = "pack."
    PACK_DESCRIPTION_KEYS = {
        "resource": "pack.resource_description",
        "behaviour": "pack.behaviour_description",
        "project": "pack.project_description",
    }

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(AnvilTranslator, cls).__new__(cls)
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """Clears the singleton instance so a fresh translator can be created."""
        cls._instance = None

    def __init__(self):
        """
        Collect localization entries during compilation, merge them with
        localization.csv, and export Minecraft .lang files.
        """
        if hasattr(self, "_initialized") and self._initialized:
            return

        self._csv_file_path = Path("localization.csv")
        self._source_language = "en_US"
        self.config = CONFIG
        self._languages = list(LANGUAGES)

        self._runtime_entries: dict[str, str] = {}
        self._entries: dict[str, dict[str, str]] = {
            language: {} for language in self._languages
        }

        self._initialized = True

        self.add_localization_entry("pack.name", self.config.DISPLAY_NAME)
        self.add_localization_entry(
            "pack.project_description", self.config.PROJECT_DESCRIPTION
        )
        self.add_localization_entry(
            "pack.resource_description", self.config.RESOURCE_DESCRIPTION
        )
        self.add_localization_entry(
            "pack.behaviour_description", self.config.BEHAVIOUR_DESCRIPTION
        )

    @staticmethod
    def _normalize_value(value) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value != value:
            return ""
        return str(value)

    @staticmethod
    def _escape_lang_value(value: str) -> str:
        """Escapes embedded line breaks so values remain single-line `.lang` entries."""
        return value.replace("\r\n", "\\n").replace("\r", "\\n").replace("\n", "\\n")

    def _read_csv_entries(
        self,
    ) -> tuple[dict[str, dict[str, str]], list[str]]:
        entries: dict[str, dict[str, str]] = {
            language: {} for language in self._languages
        }

        if not self._csv_file_path.exists():
            return entries, []

        with self._csv_file_path.open("r", newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            fieldnames = list(reader.fieldnames or [])

            if not fieldnames or fieldnames[0] != "Key":
                return entries, fieldnames

            for row in reader:
                key = self._normalize_value(row.get("Key"))
                if not key.strip():
                    continue

                for language in self._languages:
                    entries[language][key] = self._normalize_value(row.get(language))

        return entries, fieldnames

    def _write_csv(self) -> None:
        fieldnames = ["Key", *self._languages]

        with self._csv_file_path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()

            for key in self._entries[self._source_language]:
                row = {"Key": key}
                for language in self._languages:
                    row[language] = self._entries[language].get(key, "")
                writer.writerow(row)

    def _sync_csv(self) -> None:
        """
        Open the CSV once, read its current values, merge runtime entries
        while preserving manual CSV entries, and write the CSV back only when
        the headers or row data actually changed.
        """
        saved_entries, saved_fieldnames = self._read_csv_entries()
        saved_source_entries = saved_entries[self._source_language]

        source_keys: list[str] = list(saved_source_entries.keys())
        for key in self._runtime_entries:
            if key not in saved_source_entries:
                source_keys.append(key)

        changed_source_keys: set[str] = set()
        for key, value in self._runtime_entries.items():
            if (
                key in saved_source_entries
                and saved_source_entries[key] != value
            ):
                changed_source_keys.add(key)

        merged_entries: dict[str, dict[str, str]] = {
            language: {} for language in self._languages
        }

        source_entries = merged_entries[self._source_language]
        for key in source_keys:
            if key in self._runtime_entries:
                source_entries[key] = self._runtime_entries[key]
            else:
                source_entries[key] = saved_source_entries[key]

        for language in self._languages:
            if language == self._source_language:
                continue

            saved_language_entries = saved_entries[language]
            merged_language_entries = merged_entries[language]

            for key in source_keys:
                if key in changed_source_keys:
                    merged_language_entries[key] = ""
                else:
                    merged_language_entries[key] = saved_language_entries.get(key, "")

        self._entries = merged_entries

        needs_save = not self._csv_file_path.exists()
        if saved_fieldnames != ["Key", *self._languages]:
            needs_save = True

        if not needs_save:
            for language in self._languages:
                if self._entries[language] != saved_entries[language]:
                    needs_save = True
                    break

        if needs_save:
            self._write_csv()

    def add_localization_entry(self, key: str, value: str) -> None:
        """
        Add or update a localization entry in the source language.
        """
        self._runtime_entries[key] = self._normalize_value(value)

    def add_entries(self, entries: dict[str, str]) -> None:
        """
        Add multiple localization entries.
        """
        for key, value in entries.items():
            self.add_localization_entry(key, value)

    def get_localization_value(self, key: str) -> str | None:
        """
        Return the current source-language value for a localization key.
        """
        if key in self._runtime_entries:
            return self._runtime_entries[key]

        source_entries = self._entries.get(self._source_language, {})
        return source_entries.get(key)

    def format_key(self, key: str) -> str:
        """
        Format a localization key using only alphanumeric characters and dots, no starting with a digit, suitable for use in Minecraft .lang files.
        """
        formatted = "".join(
            char if char.isalnum() or char == "." else "_" for char in key
        )
        if formatted and formatted[0].isdigit():
            formatted = "_" + formatted
        return formatted

    @staticmethod
    def safe_key(text: str) -> str:
        """Display text as a safe snake_case key segment.

        Accents are dropped, `\\n` and newline breaks count as spaces, and every run of
        characters other than lowercase letters and digits becomes one `_`. Non-ASCII
        characters that cannot be transliterated to ASCII (or empty slugs) receive a
        deterministic hash suffix so distinct strings do not collide. A segment that
        would start with a digit gets a leading `_`.

        Example:
            >>> AnvilTranslator.safe_key("Captain's Log\\nDay 1")
            'captain_s_log_day_1'
        """
        normalized = unicodedata.normalize(
            "NFKD", text.replace("\\n", " ").replace("\n", " ")
        )
        stripped = "".join(
            ch for ch in normalized if unicodedata.category(ch) != "Mn"
        )
        has_non_ascii = any(ord(ch) >= 128 for ch in stripped)
        ascii_text = stripped.encode("ascii", "ignore").decode().lower()
        key = re.sub(r"[^a-z0-9]+", "_", ascii_text).strip("_")

        if not key or has_non_ascii:
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
            key = f"k_{digest}" if not key else f"{key}_{digest}"

        return f"_{key}" if key[:1].isdigit() else key

    def localize(self, text: str, prefix: str, suffix: str | None = None) -> str:
        """Adds `text` under a key made from it, and returns the key.

        The key is `<prefix>.<safe_key(text)>`, followed by `.<suffix>` when given.

        Example:
            >>> AnvilTranslator().localize("Read Book", prefix="action.interact")
            'action.interact.read_book'
        """
        key = f"{prefix}.{self.safe_key(text)}"
        if suffix:
            key = f"{key}.{suffix}"
        self.add_localization_entry(key, text)
        return key

    def _build_pack_lines(
        self, entries: dict[str, str], target: str
    ) -> list[str]:
        """
        Build the `pack.*` lines for a single pack target.

        Every key starting with `pack.` is included, except the per-target
        description keys: only the one matching `target` is kept, and it is
        renamed to `pack.description`. `pack.name` and `pack.description`
        come first, the remaining `pack.*` keys follow in sorted order.
        """
        description_keys = set(self.PACK_DESCRIPTION_KEYS.values())
        target_description_key = self.PACK_DESCRIPTION_KEYS[target]

        pack_entries: dict[str, str] = {}
        for key, value in entries.items():
            if not key.startswith(self.PACK_PREFIX):
                continue

            if key in description_keys:
                if key == target_description_key:
                    pack_entries["pack.description"] = value
                continue

            if key == "pack.description" and target_description_key in entries:
                continue

            pack_entries[key] = value

        leading_keys = ["pack.name", "pack.description"]
        ordered_keys = [key for key in leading_keys if key in pack_entries]
        ordered_keys.extend(
            sorted(key for key in pack_entries if key not in leading_keys)
        )

        return [
            f"{key}={self._escape_lang_value(pack_entries[key])}"
            for key in ordered_keys
        ]

    def __export__(self) -> None:
        """
        Export translations to Anvil's .lang file format.
        """
        self._sync_csv()

        source_entries = self._entries.get(self._source_language, {})
        languages: list[str] = []
        partial_fallbacks: list[str] = []

        for lang_code in self._languages:
            entries = self._entries.get(lang_code, {})
            if not entries:
                continue

            if lang_code != self._source_language:
                if not any(bool(value) for value in entries.values()):
                    continue

                missing_count = sum(
                    1
                    for key, value in entries.items()
                    if not value and source_entries.get(key)
                )
                if missing_count:
                    partial_fallbacks.append(f"{lang_code} ({missing_count} missing)")

                effective_entries = {
                    key: (value if value else source_entries.get(key, ""))
                    for key, value in entries.items()
                }
            else:
                effective_entries = {
                    key: (value or "") for key, value in entries.items()
                }

            languages.append(lang_code)

            other_entries = sorted(
                (key, value)
                for key, value in effective_entries.items()
                if not key.startswith(self.PACK_PREFIX)
            )

            rp_content = self._build_pack_lines(effective_entries, "resource")
            rp_content.extend(
                f"{key}={self._escape_lang_value(value)}"
                for key, value in other_entries
            )
            bp_content = self._build_pack_lines(effective_entries, "behaviour")
            world_content = self._build_pack_lines(effective_entries, "project")

            AnvilIO.file(
                f"{lang_code}.lang",
                "\n".join(rp_content),
                Path(self.config.RP_PATH, "texts"),
                "w",
            )
            AnvilIO.file(
                f"{lang_code}.lang",
                "\n".join(bp_content),
                Path(self.config.BP_PATH, "texts"),
                "w",
            )

            if self.config._TARGET == "world":
                AnvilIO.file(
                    f"{lang_code}.lang",
                    "\n".join(world_content),
                    Path(self.config._WORLD_PATH, "texts"),
                    "w",
                )

        if partial_fallbacks:
            click.echo(
                click.style(
                    f"\r[INFO]: Using {self._source_language} fallback for missing entries in: {', '.join(partial_fallbacks)}",
                    fg="yellow",
                )
            )

        AnvilIO.file(
            "languages.json",
            languages,
            Path(self.config.BP_PATH, "texts"),
            "w",
        )
        AnvilIO.file(
            "languages.json",
            languages,
            Path(self.config.RP_PATH, "texts"),
            "w",
        )

        if self.config._TARGET == "world":
            AnvilIO.file(
                "languages.json",
                languages,
                Path(self.config._WORLD_PATH, "texts"),
                "w",
            )
