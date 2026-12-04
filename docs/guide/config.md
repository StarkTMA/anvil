# Understanding Your anvilconfig.json File

This is the canonical reference for `anvilconfig.json`. The overview pages link here instead of repeating the configuration tables.

The file defines the project name, namespace, versioning, and runtime flags that Anvil uses while generating packs and bundles.

## Sections

The options are grouped by what they are used for. Each option must be in its section.

### `[PACKAGE]`

What the project is: its identity, names, descriptions and packaging target.

| Key                    | Type  | Description                                               | Default                    | Restriction                                                             | Can be Changed |
| ---------------------- | ----- | --------------------------------------------------------- | -------------------------- | ----------------------------------------------------------------------- | -------------- |
| `company`              | `str` | Company name used in the `manifest.json` authors section. | `Namespace`                | None                                                                    | Yes            |
| `namespace`            | `str` | Namespace for the project.                                | `namespace`                | 1 to 8 lowercase letters, digits or `_`, starting with a letter.        | Not Advised    |
| `project_name`         | `str` | Name of the project.                                      | `my_project`               | 1 to 16 lowercase letters, digits or `_`, starting with a letter.       | Not Advised    |
| `display_name`         | `str` | Display name of the project.                              | `My Project`               | None                                                                    | Yes            |
| `project_description`  | `str` | Description used in localized text.                       | `My Project Packs`         | None                                                                    | Yes            |
| `behavior_description` | `str` | Description of the behavior pack.                         | `My Project behavior Pack` | None                                                                    | Yes            |
| `resource_description` | `str` | Description of the resource pack.                         | `My Project Resource Pack` | None                                                                    | Yes            |
| `target`               | `str` | Packaging target; can be `world` or `addon`.              | `world`                    | None                                                                    | Yes            |

For an addon, the namespace must end with the initials of the project name, for example `stark_mp` for `my_project`. The initials also name the packs inside the Marketplace zip.

### `[MANIFEST]`

What the pack manifests carry: the release version and the UUIDs.

| Key                    | Type           | Description                                            | Default            | Restriction | Can be Changed |
| ---------------------- | -------------- | ------------------------------------------------------ | ------------------ | ----------- | -------------- |
| `release`              | `str`          | Version number of the project, used in manifest files. | `1.0.0`            | `X.X.X`     | Yes            |
| `rp_uuid`              | `list[UUIDv4]` | UUIDs of the resource packs.                           | Randomly generated | None        | Yes            |
| `bp_uuid`              | `list[UUIDv4]` | UUIDs of the behavior packs.                           | Randomly generated | None        | Yes            |
| `pack_uuid`            | `UUIDv4`       | UUID of the world template.                            | Randomly generated | None        | Yes            |
| `data_module_uuid`     | `UUIDv4`       | UUID of the data module.                               | Randomly generated | None        | Yes            |
| `resource_module_uuid` | `UUIDv4`       | UUID of the resources module.                          | Randomly generated | None        | Yes            |
| `script_module_uuid`   | `UUIDv4`       | UUID of the script module, when `scriptapi` is on.     | Randomly generated | None        | Yes            |

### `[FEATURES]`

What the project's content uses.

| Key            | Type   | Description                                             | Default | Restriction | Can be Changed |
| -------------- | ------ | ------------------------------------------------------- | ------- | ----------- | -------------- |
| `scriptapi`    | `bool` | Enable/disable ScriptAPI support.                       | `false` | None        | Yes            |
| `scriptui`     | `bool` | Enable/disable ScriptAPI/UI support.                    | `false` | None        | Yes            |
| `pbr`          | `bool` | Enable/disable physically based rendering (PBR) support. | `false` | None        | Yes            |
| `preview`      | `bool` | Target Minecraft Preview instead of Minecraft Release (controls format versions and enables Preview APIs). | `false` | None | Yes |
| `experimental` | `bool` | Enable Minecraft experimental features (independent of `preview`; works on both Release and Preview). | `false` | None | Yes |
| `random_seed`  | `bool` | Enable/disable random seed support.                     | `false` | None        | Yes            |

### `[BUILD]`

How the project is built and exported. Debug output is turned on with the `--debug` build flag, not in this file.

| Key                | Type   | Description                                                                | Default           | Restriction | Can be Changed |
| ------------------ | ------ | -------------------------------------------------------------------------- | ----------------- | ----------- | -------------- |
| `entry_point`      | `str`  | The main entry point script for the project.                               | `main.py`         | None        | Yes            |
| `js_bundle_script` | `str`  | The JavaScript bundle script for the project.                              | `node esbuild.js` | None        | Yes            |
| `minify`           | `bool` | Whether to minify the JavaScript code and JSONs during the build process.  | `false`           | None        | Yes            |
| `brarchive`        | `bool` | Whether to bake the built packs into `__brarchive/` archives, the way Minecraft's own packs are stored. Turns on `minify` and turns off `add_stamp`. Needs Minecraft 1.26.40 or newer. | `false` | None | Yes |
| `add_stamp`        | `bool` | Whether to add the Anvil header to generated files.                        | `true`            | None        | Yes            |
| `strict_rules`     | `bool` | Enable Marketplace-specific and advanced validation rules (reserved; no effect yet). | `true` | None | Yes |
| `export_target`    | `str`  | Where compiled packs are written: `release` (Minecraft Bedrock `com.mojang`), `preview` (Minecraft Bedrock Preview `com.mojang`), or `local` (`output/com.mojang`). On non-Windows platforms, `release` and `preview` fall back to `local` with a warning. | `release` (Windows) / `local` (non-Windows) | `release`, `preview`, or `local` | Yes |
| `mcaddon`          | `bool` | Whether every build packages a `.mcaddon`, as with `--mcaddon`.            | `false`           | None        | Yes            |
| `mcworld`          | `bool` | Whether every build packages a `.mcworld`, as with `--mcworld`.            | `false`           | None        | Yes            |
| `zip`              | `bool` | Whether every build packages the Marketplace zip, as with `--zip`.         | `false`           | None        | Yes            |
| `tech_notes`       | `bool` | Whether every build writes the technical notes PDF, as with `--tech-notes`. | `false`          | None        | Yes            |
| `addon_tag`        | `bool` | Whether to layer the Add-On tag over the processed key art in the Marketplace zip (the store thumbnail and the marketing key art). `marketing/keyart.png` is never changed. | `false` | None | Yes |
| `overlay`          | `bool` | Whether to paste `marketing/overlay.png` over the key art: the store thumbnail, the marketing key art and the world icon. The overlay must be exactly the size of `keyart.png`. | `false` | None | Yes |

### `[ANVIL]`

What Anvil records on its own. You don't need to edit it.

| Key               | Type  | Description                                                   | Default    | Restriction                                         | Can be Changed |
| ----------------- | ----- | ------------------------------------------------------------- | ---------- | --------------------------------------------------- | -------------- |
| `last_check`      | `str` | Last time Anvil checked `@Mojang/bedrock-sample` for updates. | `datetime` | None                                                | Not Advised    |
| `vanilla_version` | `str` | The latest Minecraft version Anvil found.                     | `1.20.12`  | Automatically pulled from `@Mojang/bedrock-sample`. | No             |

## Example

```json
{
	"package": {
		"company": "StarkTMA",
		"namespace": "stark_mp",
		"project_name": "my_project",
		"display_name": "My Project",
		"project_description": "My Project Packs",
		"behavior_description": "My Project behavior Pack",
		"resource_description": "My Project Resource Pack",
		"target": "world"
	},
	"manifest": {
		"release": "1.0.0",
		"rp_uuid": ["00000000-0000-0000-0000-000000000000"],
		"bp_uuid": ["00000000-0000-0000-0000-000000000000"],
		"pack_uuid": "00000000-0000-0000-0000-000000000000",
		"data_module_uuid": "00000000-0000-0000-0000-000000000000",
		"resource_module_uuid": "00000000-0000-0000-0000-000000000000",
		"script_module_uuid": "00000000-0000-0000-0000-000000000000"
	},
	"features": {
		"scriptapi": true,
		"scriptui": true,
		"pbr": false,
		"preview": false,
		"experimental": false,
		"random_seed": false
	},
	"build": {
		"entry_point": "main.py",
		"js_bundle_script": "node esbuild.js",
		"minify": false,
		"brarchive": false,
		"add_stamp": true,
		"strict_rules": true,
		"export_target": "release",
		"mcaddon": false,
		"mcworld": false,
		"zip": false,
		"tech_notes": false,
		"addon_tag": false,
		"overlay": false
	},
	"anvil": {
		"last_check": "2024-01-16 19:06:58",
		"vanilla_version": "1.20.50.3"
	}
}
```

## Notes

- The `anvilconfig.json` file is automatically generated when you run the `anvil init` (or `anvil create`) command. You can modify the file at any time, but be cautious—some changes might have unexpected results.
- Project options that are not exposed as CLI flags during initialization (such as `pbr` and `random_seed`) are configured directly in this file under the `features` section.
- Missing keys in the `anvilconfig.json` file will be automatically handled by Anvil during runtime.
- You can add additional information to the `anvilconfig.json` file through the Anvil API. This is particularly useful for storing metadata not required during the project generation.
