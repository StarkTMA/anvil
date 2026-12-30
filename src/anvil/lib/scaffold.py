"""The files `anvil init` and the build write next to a project's code: the npm, TypeScript,
esbuild, VS Code and GitHub workflow files, the Python entry point, `.gitignore` and
`.editorconfig`. JSON files are returned as dicts, the others as text."""

from pathlib import Path, PurePosixPath

from anvil.__version__ import __version__
from anvil.lib.lib import PREVIEW_COM_MOJANG, RELEASE_COM_MOJANG

__all__ = [
    "code_workspace",
    "editorconfig",
    "esbuild_js",
    "github_workflows",
    "gitignore",
    "main_py",
    "package_json",
    "ts_constants",
    "tsconfig",
    "vscode_launch",
    "write_github_workflows",
]


def package_json(
    project_name: str, version: str, description: str, author: str
) -> dict:
    """The project's `package.json`.

    Args:
        project_name (str): The npm package name.
        version (str): The package version.
        description (str): The package description.
        author (str): The package author.
    """
    return {
        "name": project_name,
        "version": version,
        "description": description,
        "type": "module",
        "scripts": {"build": "node esbuild.js", "test": "npx tsc --noemit"},
        "keywords": [],
        "author": author,
        "license": "ISC",
    }


def tsconfig(out_dir: str | Path) -> dict:
    """The project's `tsconfig.json`.

    Args:
        out_dir (str | Path): The behavior pack folder. Scripts compile to its `scripts`
            folder.
    """
    return {
        "compilerOptions": {
            "target": "ESNext",
            "module": "es2020",
            "declaration": False,
            "rootDir": "./scripts/javascript",
            "strict": True,
            "isolatedModules": True,
            "noUnusedLocals": True,
            "noUnusedParameters": True,
            "noImplicitReturns": True,
            "noFallthroughCasesInSwitch": True,
            "pretty": True,
            "noEmit": True,
            "esModuleInterop": True,
            "moduleResolution": "bundler",
            "resolveJsonModule": True,
            "forceConsistentCasingInFileNames": True,
            "lib": ["ESNext"],
        },
        "include": ["scripts/javascript/**/*"],
        "exclude": ["node_modules"],
    }


def vscode_launch(
    source_map_root: str | Path,
    local_root: str | Path,
    script_uuid: str,
    project_name: str,
) -> dict:
    """The `.vscode/launch.json` that attaches the Minecraft script debugger.

    Args:
        source_map_root (str | Path): The folder of the compiled scripts and their source
            maps.
        local_root (str | Path): The folder of the TypeScript sources.
        script_uuid (str): The UUID of the behavior pack's script module.
        project_name (str): The project name, shown in the debug configuration.
    """
    return {
        "version": "0.3.0",
        "configurations": [
            {
                "type": "minecraft-js",
                "request": "attach",
                "name": f"Debug {project_name}",
                "mode": "listen",
                "targetModuleUuid": script_uuid,
                "localRoot": Path(local_root).as_posix(),
                "sourceMapRoot": Path(source_map_root).as_posix(),
                "generatedSourceRoot": Path(source_map_root).as_posix(),
                "port": 19144,
            }
        ],
    }


def code_workspace(
    name: str,
    path: str | Path,
    preview: bool = False,
    dev_res_path: str | Path | None = None,
    dev_beh_path: str | Path | None = None,
) -> dict:
    """The project's VS Code workspace: the project folder and the development pack folders
    of Minecraft and Minecraft Preview.

    Args:
        name (str): The name of the project folder in the workspace.
        path (str | Path): The project folder.
        preview (bool, optional): Whether the development packs are Minecraft Preview's.
        dev_res_path (str | Path, optional): The development resource packs folder, when it
            is not the game's.
        dev_beh_path (str | Path, optional): The development behavior packs folder, when it
            is not the game's.
    """
    com_mojang = PREVIEW_COM_MOJANG if preview else RELEASE_COM_MOJANG
    dev_res_path = Path(dev_res_path or com_mojang / "development_resource_packs")
    dev_beh_path = Path(dev_beh_path or com_mojang / "development_behavior_packs")
    folders = [
        (name, path),
        ("Dev Resource Packs", dev_res_path / f"RP_{name}"),
        ("Dev Behavior Packs", dev_beh_path / f"BP_{name}"),
    ]
    return {
        "folders": [
            {"name": folder, "path": Path(location).as_posix()}
            for folder, location in folders
        ]
    }


def globals_ts() -> str:
    """The `constants.ts` that gives the scripts the project's namespace and name."""
    return (
        "declare const NAMESPACE: string;\n"
        "declare const PROJECT_NAME: string;\n"
        "declare const DEBUG: boolean;\n"
    )


def main_py() -> str:
    """The project's Python entry point, `scripts/python/main.py`."""
    return (
        "from anvil import *\n"
        "\n"
        'if __name__ == "__main__":\n'
        "    ANVIL.compile()\n"
    )


def gitignore() -> str:
    """The project's `.gitignore`."""
    return _GITIGNORE


def editorconfig() -> str:
    """The project's `.editorconfig`."""
    return _EDITORCONFIG


def esbuild_js() -> str:
    """The `esbuild.js` that bundles the TypeScript scripts. It reads `minify` and
    `scriptui` from `anvilconfig.json` and takes the output folder as `--outdir=`."""
    return _ESBUILD


def github_workflows(project_name: str) -> dict[PurePosixPath, str]:
    """The GitHub Actions files that build and release the project when its version
    changes, by their path in the project.

    `release.yml` runs one focused workflow per job: `anvil-version.yml` detects a new
    version, `anvil-package.yml` builds the brarchive `.mcaddon` or `.mcworld`,
    `anvil-marketplace-zip.yml` builds the Marketplace zip with loose packs, and
    `anvil-publish.yml` creates the release. The package and the zip build at the same
    time on separate runners. A zip that fails to build, or a world without a world
    preset, only leaves the zip out of the release. The `anvil-setup` action they share
    installs exactly the Anvil version recorded in `anvilconfig.json`
    (`anvil.anvil_version`), with the version of Anvil that wrote it as the fallback.

    Args:
        project_name (str): The project name, shown in the release workflow name.
    """
    workflows = PurePosixPath(".github", "workflows")
    return {
        workflows
        / "release.yml": _WORKFLOW_RELEASE.replace("__PROJECT_NAME__", project_name),
        workflows / "anvil-version.yml": _WORKFLOW_VERSION,
        workflows / "anvil-package.yml": _WORKFLOW_PACKAGE,
        workflows / "anvil-marketplace-zip.yml": _WORKFLOW_MARKETPLACE_ZIP,
        workflows / "anvil-publish.yml": _WORKFLOW_PUBLISH,
        PurePosixPath(".github", "actions", "anvil-setup", "action.yml"): (
            _ACTION_SETUP.replace("__ANVIL_VERSION__", __version__)
        ),
    }


def write_github_workflows(project_name: str) -> None:
    """Writes the files of `github_workflows` into the project, replacing older ones."""
    from anvil.lib.lib import AnvilIO

    for path, content in github_workflows(project_name).items():
        AnvilIO.file(path.name, content, Path(path.parent), "w", stamp=False)


# region Texts


_GITIGNORE = """\
# Byte-compiled / optimized / DLL files
__pycache__/
*.py[cod]
*.pyd
*.so
*$py.class

# Distribution / packaging
build/
dist/
.eggs/
pip-wheel-metadata/
*.egg-info/
*.egg
MANIFEST

# Unit test / coverage reports
htmlcov/
.coverage
.coverage.*
.cache
coverage.xml
*.py,cover
.pytest_cache/

# MkDocs output
site/

# Environments
.env
.venv
env/
venv/
ENV/

# Typescript/Javascript
node_modules/

# Anvil
.vscode/
output/
TODO.md
.copilot-*
copilot-instructions.md
"""

_EDITORCONFIG = """\
root = true

[*]
charset = utf-8
end_of_line = lf
indent_style = tab
indent_size = 4
insert_final_newline = true
trim_trailing_whitespace = true

[*.{yml,yaml}]
indent_style = space
indent_size = 2
"""

_ESBUILD = """\
import esbuild from "esbuild";
import path from "path";
import { fileURLToPath } from "url";
import { mkdirSync, writeFileSync, readFileSync } from "fs";

// Read anvilconfig.json next to this file
const configPath = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "anvilconfig.json");
const anvilConfig = JSON.parse(readFileSync(configPath, "utf8"));
const minify = anvilConfig.build?.minify || process.argv.includes("--minify");
const scriptui = anvilConfig.features?.scriptui ?? false;
const debug = process.argv.includes("--debug");
const namespace = anvilConfig.package.namespace;
const project_name = anvilConfig.package.project_name;

// Resolve outDir exclusively from the --outdir argument
const outDir = process.argv
	.find((arg) => arg.startsWith("--outdir="))
	?.split("=")
	.slice(1)
	.join("=")
	.replace(/^["']|["']$/g, "");

if (!outDir) {
	console.error("Error: Missing required --outdir argument.");
	process.exit(1);
}

const tsconfigPath = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "tsconfig.json");

const removeFileSchemePlugin = {
	name: "remove-file-scheme",
	setup(build) {
		build.onEnd((result) => {
			if (!result.outputFiles?.length) return;

			for (const file of result.outputFiles) {
				if (!file.path.endsWith(".map")) continue;

				const map = JSON.parse(Buffer.from(file.contents).toString("utf8"));

				map.sources = map.sources.map((src) => {
					if (src.startsWith("file://")) {
						try {
							src = fileURLToPath(src);
						} catch {
							src = src.replace("file://", "");
						}
					}
					return src;
				});

				file.contents = Buffer.from(JSON.stringify(map));
			}
		});
	},
};

const external = ["@minecraft/server"];
if (scriptui) {
	external.push("@minecraft/server-ui");
}

const result = await esbuild.build({
	entryPoints: ["scripts/javascript/main.ts"],
	bundle: true,
	format: "esm",
	sourcemap: true,
	minify: minify,
	outdir: outDir,
	external: external,
	tsconfig: tsconfigPath,
	write: false,
	plugins: [removeFileSchemePlugin],
	define: {
		NAMESPACE: JSON.stringify(namespace),
		PROJECT_NAME: JSON.stringify(project_name),
		DEBUG: JSON.stringify(debug),
	},
});

for (const f of result.outputFiles ?? []) {
	mkdirSync(path.dirname(f.path), { recursive: true });
	writeFileSync(f.path, f.contents);
}
"""

_WORKFLOW_RELEASE = r"""name: Release __PROJECT_NAME__

on:
  push:
    branches:
      - main
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: release-${{ github.ref }}
  cancel-in-progress: false

jobs:
  version:
    uses: ./.github/workflows/anvil-version.yml

  package:
    needs: version
    if: needs.version.outputs.should_release == 'true'
    uses: ./.github/workflows/anvil-package.yml
    with:
      target: ${{ needs.version.outputs.target }}

  marketplace_zip:
    needs: version
    if: needs.version.outputs.should_release == 'true'
    uses: ./.github/workflows/anvil-marketplace-zip.yml

  publish:
    needs: [version, package, marketplace_zip]
    if: always() && needs.version.outputs.should_release == 'true' && needs.package.result == 'success'
    permissions:
      contents: write
    uses: ./.github/workflows/anvil-publish.yml
    with:
      version: ${{ needs.version.outputs.version }}
      project_name: ${{ needs.version.outputs.project_name }}
      target: ${{ needs.version.outputs.target }}
      zip_status: ${{ needs.marketplace_zip.outputs.status || 'failed' }}
"""

_WORKFLOW_VERSION = r"""name: Anvil version

# Reads the release version and target from anvilconfig.json. A release is made only
# when the tag for this version does not exist yet.
on:
  workflow_call:
    outputs:
      version:
        value: ${{ jobs.detect.outputs.version }}
      target:
        value: ${{ jobs.detect.outputs.target }}
      project_name:
        value: ${{ jobs.detect.outputs.project_name }}
      should_release:
        value: ${{ jobs.detect.outputs.should_release }}

jobs:
  detect:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    outputs:
      version: ${{ steps.version.outputs.version }}
      target: ${{ steps.version.outputs.target }}
      project_name: ${{ steps.version.outputs.project_name }}
      should_release: ${{ steps.version.outputs.should_release }}

    steps:
      - name: Check out repository
        uses: actions/checkout@v4

      - name: Detect version bump
        id: version
        env:
          GITHUB_TOKEN: ${{ github.token }}
          GITHUB_REPOSITORY: ${{ github.repository }}
        run: |
          python3 - <<'PY'
          import json, os, urllib.request, urllib.error
          from pathlib import Path

          config_path = Path("anvilconfig.json")
          if not config_path.exists():
              raise SystemExit("anvilconfig.json not found")

          config = json.loads(config_path.read_text(encoding="utf-8"))
          version = str(config["manifest"]["release"]).strip()
          target = str(config["package"].get("target", "world")).strip().lower()
          project_name = str(config["package"]["display_name"]).strip()

          if target not in ("addon", "world"):
              raise SystemExit(f"Unsupported package target: {target!r}")

          # Any API failure other than "not found" fails the job instead of guessing.
          repo = os.environ["GITHUB_REPOSITORY"]
          request = urllib.request.Request(
              f"https://api.github.com/repos/{repo}/releases/tags/v{version}",
              headers={
                  "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                  "Accept": "application/vnd.github+json",
              },
          )
          try:
              urllib.request.urlopen(request, timeout=30).close()
              should_release = False
          except urllib.error.HTTPError as error:
              if error.code != 404:
                  raise
              should_release = True

          for label, val in (("version", version), ("target", target), ("project_name", project_name)):
              if "\n" in val or "\r" in val:
                  raise SystemExit(f"Invalid newline in {label}: {val!r}")

          with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8", newline="\n") as f:
              f.write(f"version={version}\ntarget={target}\nproject_name={project_name}\nshould_release={'true' if should_release else 'false'}\n")
          PY
"""

_WORKFLOW_PACKAGE = r"""name: Anvil package

# Builds the release package with brarchive packs: a .mcaddon for an addon, a .mcworld
# for a world. The release is not made when this fails.
on:
  workflow_call:
    inputs:
      target:
        required: true
        type: string

env:
  PYTHONUTF8: "1"

jobs:
  package:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    defaults:
      run:
        shell: bash

    steps:
      - name: Check out repository
        uses: actions/checkout@v4

      - name: Set up Anvil
        uses: ./.github/actions/anvil-setup

      - name: Build release package
        env:
          TARGET: ${{ inputs.target }}
        run: |
          set -eo pipefail
          mkdir -p dist
          if [ "$TARGET" == "addon" ]; then
            anvil build --brarchive --mcaddon --tech-notes
            mv output/*.mcaddon dist/
          else
            anvil build --brarchive --mcworld --tech-notes
            mv output/*.mcworld dist/
          fi
          if [ -f output/technical_notes.pdf ]; then
            mv output/technical_notes.pdf dist/
          fi

      - name: Upload release package
        uses: actions/upload-artifact@v4
        with:
          name: release-package
          path: dist/
          if-no-files-found: error
"""

_WORKFLOW_MARKETPLACE_ZIP = r"""name: Anvil Marketplace zip

# Builds the Marketplace zip, always with loose packs. A world without a world preset
# makes no zip, and a failed build, such as missing marketing art, only leaves the zip
# out of the release. `status` is built, skipped or failed.
on:
  workflow_call:
    outputs:
      status:
        value: ${{ jobs.zip.outputs.status }}

env:
  PYTHONUTF8: "1"

jobs:
  zip:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    defaults:
      run:
        shell: bash
    outputs:
      status: ${{ steps.collect.outputs.status }}

    steps:
      - name: Check out repository
        uses: actions/checkout@v4

      - name: Set up Anvil
        uses: ./.github/actions/anvil-setup

      - name: Build Marketplace zip
        id: build
        continue-on-error: true
        run: anvil build --no-brarchive --zip

      - name: Collect Marketplace zip
        id: collect
        env:
          BUILD_OUTCOME: ${{ steps.build.outcome }}
        run: |
          mkdir -p dist
          status=failed
          if [ "$BUILD_OUTCOME" == "success" ]; then
            status=skipped
            for file in output/*.zip; do
              if [ -f "$file" ]; then
                mv "$file" dist/
                status=built
              fi
            done
          fi
          echo "status=$status" >> "$GITHUB_OUTPUT"

      - name: Upload Marketplace zip
        if: steps.collect.outputs.status == 'built'
        uses: actions/upload-artifact@v4
        with:
          name: release-marketplace-zip
          path: dist/
          if-no-files-found: error
"""

_WORKFLOW_PUBLISH = r"""name: Anvil publish

# Creates the GitHub release with the package and, when it was built, the zip.
on:
  workflow_call:
    inputs:
      version:
        required: true
        type: string
      project_name:
        required: true
        type: string
      target:
        required: true
        type: string
      zip_status:
        required: true
        type: string

permissions:
  contents: write

jobs:
  publish:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    permissions:
      contents: write

    steps:
      - name: Check out repository
        uses: actions/checkout@v4

      - name: Download release files
        uses: actions/download-artifact@v4
        with:
          pattern: release-*
          merge-multiple: true
          path: dist

      - name: Collect release files
        id: artifacts
        env:
          TARGET: ${{ inputs.target }}
          ZIP_STATUS: ${{ inputs.zip_status }}
        run: |
          python3 - <<'PY'
          import os, subprocess
          from pathlib import Path

          required = ".mcaddon" if os.environ["TARGET"] == "addon" else ".mcworld"
          files = sorted(
              p.as_posix()
              for p in Path("dist").glob("*")
              if p.is_file() and p.suffix in [".mcaddon", ".mcworld", ".zip", ".pdf"]
          )
          if not any(f.endswith(required) for f in files):
              raise SystemExit(f"The release package has no {required} file: {files}")
          if os.environ["ZIP_STATUS"] == "failed":
              print("::warning::The Marketplace zip failed to build; the release has no .zip.")
          elif os.environ["ZIP_STATUS"] == "skipped":
              print("::notice::No Marketplace zip was made (a world needs a world preset).")

          with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8", newline="\n") as f:
              f.write("files<<EOF\n")
              for file in files:
                  f.write(f"{file}\n")
              f.write("EOF\n")

          notes = subprocess.check_output(["git", "log", "-1", "--pretty=%B"]).decode()
          Path("release-notes.md").write_text(notes, encoding="utf-8")
          PY

      - name: Create GitHub release
        uses: softprops/action-gh-release@v2
        with:
          tag_name: v${{ inputs.version }}
          target_commitish: ${{ github.sha }}
          name: ${{ inputs.project_name }} v${{ inputs.version }}
          body_path: release-notes.md
          fail_on_unmatched_files: true
          files: ${{ steps.artifacts.outputs.files }}
"""

_ACTION_SETUP = r"""name: Set up Anvil
description: Installs Python, Node.js, the project's Anvil version and its dependencies, and exports the packs into output/.

runs:
  using: composite
  steps:
    - name: Set up Python
      uses: actions/setup-python@v5
      with:
        python-version: "3.15"

    - name: Set up Node.js
      uses: actions/setup-node@v4
      with:
        node-version: "24"

    - name: Install Anvil and dependencies
      shell: bash
      run: |
        python -m pip install --upgrade pip
        ANVIL_VERSION=$(python -c 'import json; print(json.load(open("anvilconfig.json", encoding="utf-8")).get("anvil", {}).get("anvil_version") or "__ANVIL_VERSION__")')
        python -m pip install "mcanvil==$ANVIL_VERSION"
        if [ -f requirements.txt ]; then
          python -m pip install -r requirements.txt
        fi
        if [ -f package-lock.json ]; then
          npm ci
        elif [ -f package.json ]; then
          npm install
        fi

    - name: Enable local export
      shell: bash
      run: |
        python - <<'PY'
        import json
        from pathlib import Path

        path = Path("anvilconfig.json")
        config = json.loads(path.read_text(encoding="utf-8"))
        config.setdefault("build", {})["export_target"] = "local"
        path.write_text(json.dumps(config, indent=4), encoding="utf-8")
        PY
"""

# endregion
