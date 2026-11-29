#!/usr/bin/env python3
"""Build the package a plugin directory wants when the repository as it stands will not do.

Claude Code, Cursor and Grok take the plugin straight from this repository.
The OpenAI plugin directory takes a ZIP upload and refuses one that contains
lifecycle hooks, so the Codex package is the plugin without its hooks and
without the other hosts' manifests. Installing from this repository with
`codex plugin marketplace add` keeps the hooks.

Usage:
    python scripts/package.py codex     # writes dist/paradime-dino-ai-codex.zip
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugins" / "dino-ai"
DIST = REPO / "dist"

# Left out of the Codex package: hooks (refused by the directory), files only
# another host reads (manifests, MCP configs, rules), and the hook scripts
# nothing would call.
CODEX_EXCLUDED_DIRS = {".claude-plugin", ".cursor-plugin", ".grok-plugin", "hooks", "mcp", "rules", "__pycache__"}
CODEX_EXCLUDED_FILES = {"scripts/router/prompt_filter.py", "scripts/router/session_start.py",
                        "scripts/router/context.py", "scripts/router/intents.py"}
NEVER_PACKAGED = {".DS_Store", "Thumbs.db"}


def codex_files():
    for path in sorted(PLUGIN.rglob("*")):
        relative = path.relative_to(PLUGIN)
        if path.is_symlink():
            raise SystemExit(f"Symlinks cannot be packaged: {relative}")
        if not path.is_file() or path.name in NEVER_PACKAGED or path.suffix == ".pyc":
            continue
        if CODEX_EXCLUDED_DIRS.intersection(relative.parts) or relative.as_posix() in CODEX_EXCLUDED_FILES:
            continue
        yield path, relative


def build_codex() -> Path:
    manifest_path = PLUGIN / ".codex-plugin" / "plugin.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.pop("hooks", None)
    name = manifest["name"]

    DIST.mkdir(exist_ok=True)
    target = DIST / f"{name}-codex.zip"
    count = 0
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, relative in codex_files():
            arcname = f"{name}/{relative.as_posix()}"
            if path == manifest_path:
                archive.writestr(arcname, json.dumps(manifest, indent=2) + "\n")
            else:
                archive.write(path, arcname)
            count += 1

    with zipfile.ZipFile(target) as archive:
        names = archive.namelist()
        packaged = json.loads(archive.read(f"{name}/.codex-plugin/plugin.json"))
    if "hooks" in packaged or any("/hooks/" in entry for entry in names):
        raise SystemExit("The Codex package still contains hooks.")
    if not any(entry.endswith("/SKILL.md") for entry in names):
        raise SystemExit("The Codex package contains no skills.")
    print(f"Wrote {target.relative_to(REPO)} ({count} files, version {manifest['version']})")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", choices=["codex"])
    args = parser.parse_args()
    if args.target == "codex":
        build_codex()
    return 0


if __name__ == "__main__":
    sys.exit(main())
