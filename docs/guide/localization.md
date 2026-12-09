# Localization in Anvil

This page explains how Anvil handles localization keys and `localization.csv`, and how languages are exported to Minecraft `.lang` files.

---

## How keys are created

Whenever you pass a **plain string** to an Anvil component, Anvil automatically:

1. **Creates a localization key** for that string, and
2. **Writes the key–value pair** into `localization.csv` at your project root.

```py title="examples that create keys"
ItemDisplayName("Arcane User Guide")
BlockDisplayName("Enchanting Plus Table")
# Any other component argument that is a plain string will be tracked too
```

!!! info "Where it goes"
    The English source string is saved under the **`en_US` column** as the value for the generated key. The **same key** is also created in the **other Minecraft-supported locale columns** inside the same CSV, with empty values until you translate them.

---

## Translating other languages

Open `localization.csv` and fill in translations in any non-`en_US` language column (including `ja_JP`, `ko_KR`, and all other official Minecraft Bedrock locales).

- Any language column with at least one translated value is exported to `<locale>.lang` and listed in `languages.json`.
- Untranslated cells in a partially translated language fall back to the `en_US` value in the exported `.lang` file, while remaining empty in `localization.csv` so you can see what still needs translation.
- Language columns with no translations are skipped automatically.

---

## What happens when strings change

* If you **change** the source text in code, the corresponding **key's value is updated** in `en_US` and stale translations for that key are cleared in the other language columns.
* Manual rows added directly to `localization.csv` are **preserved** across builds and exported alongside generated keys.
* Embedded line breaks in values are escaped to `\n` automatically when writing `.lang` files.

---

## Quick checklist

* Use **plain strings** in components; Anvil will create keys automatically.
* Manage translations directly in `localization.csv` (`en_US` is the source of truth).
* Partially translated locales export with `en_US` fallback for missing entries; completely empty locale columns are omitted from `languages.json`.
