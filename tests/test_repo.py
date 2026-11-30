"""Checks on the repository itself: manifests, skills, licenses and what the plugin directories refuse."""
import json
import re
import unittest
from pathlib import Path

import _paths
from _paths import PLUGIN, REPO, SKILLS

PLUGIN_NAME = "paradime"
MARKETPLACE_NAME = "paradime"
SKILL_LICENSE = "Paradime Skills License. See LICENSE-SKILLS.md"

EXPECTED_SKILLS = {
    "paradime-router",
    "paradime-connect",
    "paradime-create-workspace",
    "bolt-create-pipeline",
    "bolt-fix-pipeline",
    "bolt-pipeline-status",
    "discovery-metadata",
    "lineage-dependencies",
    "sql-query",
    "warehouse-metadata",
    "data-visualization",
    "claude-dashboard",
    "streamlit-app",
    "react-data-app",
    "dinoai-agents",
    "dlt-ingestion-pipeline",
}

MANIFESTS = {
    "claude": PLUGIN / ".claude-plugin" / "plugin.json",
    "codex": PLUGIN / ".codex-plugin" / "plugin.json",
    "cursor": PLUGIN / ".cursor-plugin" / "plugin.json",
    "grok": PLUGIN / ".grok-plugin" / "plugin.json",
}
MARKETPLACES = {
    "claude": REPO / ".claude-plugin" / "marketplace.json",
    "codex": REPO / ".agents" / "plugins" / "marketplace.json",
    "cursor": REPO / ".cursor-plugin" / "marketplace.json",
    "grok": REPO / ".grok-plugin" / "marketplace.json",
}

# Shapes of real credentials. Placeholders such as prdm_cmp_... do not match.
SECRET_PATTERNS = [
    re.compile(r"prdm_(cmp|wsp)_[A-Za-z0-9]{16,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{32,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"),
]
TEXT_SUFFIXES = {
    ".md", ".mdc", ".json", ".py", ".sh", ".ps1", ".mjs", ".js", ".ts", ".tsx", ".yml", ".yaml",
    ".graphql", ".html", ".css", ".txt", ".toml", ".sql", ".csv", ".svg", "",
}
SKIP_DIRS = {".git", "node_modules", "dist", "__pycache__", ".venv"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def repo_files():
    for path in REPO.rglob("*"):
        if path.is_file() and not SKIP_DIRS.intersection(path.relative_to(REPO).parts):
            yield path


def plugin_files():
    return [p for p in repo_files() if PLUGIN in p.parents]


def frontmatter(skill_md):
    """Parse the small YAML subset skills use: scalars and one nested string map."""
    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise AssertionError(f"{skill_md} has no frontmatter")
    block = text[4:].split("\n---\n", 1)[0]
    data, parent = {}, None
    for line in block.splitlines():
        if not line.strip():
            continue
        key, _, value = line.strip().partition(":")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if line.startswith(" "):
            data[parent][key] = value
        elif value:
            data[key] = value
        else:
            data[key], parent = {}, key
    return data


class ManifestTests(unittest.TestCase):
    def test_same_name_version_and_description_everywhere(self):
        manifests = {host: load(path) for host, path in MANIFESTS.items()}
        for field in ("name", "version", "description"):
            values = {host: manifest[field] for host, manifest in manifests.items()}
            self.assertEqual(len(set(values.values())), 1, f"{field} differs: {values}")
        self.assertEqual(manifests["claude"]["name"], PLUGIN_NAME)
        self.assertRegex(manifests["claude"]["version"], r"^\d+\.\d+\.\d+$")

    def test_marketplaces_point_at_the_plugin(self):
        for host, path in MARKETPLACES.items():
            with self.subTest(host=host):
                marketplace = load(path)
                self.assertEqual(marketplace["name"], MARKETPLACE_NAME)
                (entry,) = marketplace["plugins"]
                self.assertEqual(entry["name"], PLUGIN_NAME)
                source = entry["source"]
                location = source if isinstance(source, str) else source["path"]
                self.assertEqual((REPO / location).resolve(), PLUGIN)

    def test_paths_in_manifests_exist(self):
        for host, path in MANIFESTS.items():
            manifest = load(path)
            candidates = [manifest.get(key) for key in ("skills", "hooks", "rules", "icon", "logo", "mcpServers")]
            interface = manifest.get("interface", {})
            candidates += [interface.get("logo"), interface.get("composerIcon")]
            for value in filter(None, candidates):
                with self.subTest(host=host, path=value):
                    self.assertTrue((PLUGIN / value).exists(), value)

    def test_codex_interface_limits(self):
        interface = load(MANIFESTS["codex"])["interface"]
        self.assertLessEqual(len(interface["displayName"]), 30)
        self.assertLessEqual(len(interface["shortDescription"]), 30)
        self.assertLessEqual(len(interface["longDescription"]), 4000)
        self.assertLessEqual(len(interface["defaultPrompt"]), 3)
        self.assertTrue(all(len(prompt) <= 128 for prompt in interface["defaultPrompt"]))
        for key in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
            self.assertTrue(interface[key].startswith("https://"), key)

    def test_no_default_hooks_file(self):
        # Each host is pointed at its own hooks file. A hooks/hooks.json would be
        # loaded by hosts whose hook format or plugin-root variable differs.
        self.assertFalse((PLUGIN / "hooks" / "hooks.json").exists())
        self.assertNotIn("hooks", load(MANIFESTS["grok"]))

    def test_mcp_server_per_host(self):
        def server(host):
            relative = load(MANIFESTS[host])["mcpServers"]
            servers = load(PLUGIN / relative)["mcpServers"]
            self.assertEqual(list(servers), ["paradime"], host)
            return servers["paradime"]

        claude_manifest = load(MANIFESTS["claude"])
        option = claude_manifest["userConfig"]["mcp_url"]
        self.assertEqual(option["type"], "string")
        self.assertFalse(option.get("required", False))
        self.assertEqual(server("claude"), {"type": "http", "url": "${user_config.mcp_url}"})

        cursor_variables = load(MANIFESTS["cursor"])["variables"]["properties"]
        self.assertIn("PARADIME_MCP_URL", cursor_variables)
        self.assertEqual(server("cursor")["url"], "${PARADIME_MCP_URL}")

        self.assertEqual(server("grok"), {"type": "http", "url": "${PARADIME_MCP_URL}"})

        # Codex has no per-user value, and its directory needs a fixed endpoint.
        self.assertNotIn("mcpServers", load(MANIFESTS["codex"]))

    def test_no_default_mcp_file(self):
        # Hosts auto-load these names, and each host writes the URL placeholder differently.
        for name in (".mcp.json", "mcp.json"):
            self.assertFalse((PLUGIN / name).exists(), name)

    def test_codex_package_leaves_out_hooks_and_mcp(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location("package", REPO / "scripts" / "package.py")
        package = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(package)
        parts = {relative.parts[0] for _, relative in package.codex_files()}
        self.assertTrue({"hooks", "mcp", "rules", ".claude-plugin"}.isdisjoint(parts), parts)
        self.assertIn(".codex-plugin", parts)
        self.assertIn("skills", parts)

    def test_hook_commands_run_files_that_exist(self):
        hooks = load(PLUGIN / "hooks" / "prompt-hooks.json")["hooks"]
        self.assertEqual(set(hooks), {"SessionStart", "UserPromptSubmit"})
        for groups in hooks.values():
            for group in groups:
                for hook in group["hooks"]:
                    paths = re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\"\s]+)", hook["command"])
                    self.assertEqual(len(paths), 2, hook["command"])
                    for relative in paths:
                        self.assertTrue((PLUGIN / relative).is_file(), relative)
        cursor = load(PLUGIN / "hooks" / "cursor-hooks.json")
        for entries in cursor["hooks"].values():
            for entry in entries:
                for relative in re.findall(r"\./(\S+)", entry["command"]):
                    self.assertTrue((PLUGIN / relative).is_file(), relative)


class SkillTests(unittest.TestCase):
    def skills(self):
        return sorted(path.parent for path in SKILLS.glob("*/SKILL.md"))

    def test_the_expected_skills_exist(self):
        self.assertEqual({path.name for path in self.skills()}, EXPECTED_SKILLS)

    def test_frontmatter(self):
        for skill in self.skills():
            with self.subTest(skill=skill.name):
                data = frontmatter(skill / "SKILL.md")
                self.assertEqual(set(data), {"name", "description", "license", "metadata"})
                self.assertEqual(data["name"], skill.name)
                self.assertRegex(data["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
                self.assertLessEqual(len(data["name"]), 64)
                self.assertTrue(20 <= len(data["description"]) <= 1024, len(data["description"]))
                self.assertNotRegex(data["description"], r"[<>]")
                # An unquoted YAML value ends at ": " or " #".
                raw = next(
                    line for line in (skill / "SKILL.md").read_text().splitlines() if line.startswith("description:")
                )
                if not raw.split(":", 1)[1].strip().startswith(('"', "'", ">", "|")):
                    self.assertNotRegex(raw.split(":", 1)[1], r": | #")
                self.assertEqual(data["license"], SKILL_LICENSE)
                self.assertEqual(data["metadata"]["author"], "Paradime")
                self.assertEqual(data["metadata"]["version"], load(MANIFESTS["claude"])["version"])

    def test_skill_bodies_are_a_readable_size(self):
        for skill in self.skills():
            with self.subTest(skill=skill.name):
                lines = (skill / "SKILL.md").read_text().splitlines()
                self.assertLessEqual(len(lines), 500)

    def test_relative_links_resolve(self):
        link = re.compile(r"\]\((?!https?://|mailto:|#)([^)#\s]+)(#[^)]*)?\)")
        for skill in self.skills():
            for document in skill.rglob("*.md"):
                if "node_modules" in document.parts:
                    continue
                for target, _ in link.findall(document.read_text(encoding="utf-8")):
                    with self.subTest(document=str(document.relative_to(SKILLS)), target=target):
                        self.assertTrue((document.parent / target).exists())

    def test_graphql_files_hold_one_balanced_operation(self):
        files = list(SKILLS.glob("*/references/graphql/*.graphql"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(file=str(path.relative_to(SKILLS))):
                text = re.sub(r"#.*", "", path.read_text(encoding="utf-8"))
                text = re.sub(r'"""[\s\S]*?"""|"(\\.|[^"\\])*"', '""', text)
                self.assertEqual(text.count("{"), text.count("}"))
                self.assertEqual(text.count("("), text.count(")"))
                self.assertRegex(text.strip(), r"^(query|mutation|fragment)\b")
                self.assertEqual(len(re.findall(r"^(query|mutation)\b", text, re.M)), 1)

    def test_example_agents_use_documented_tools(self):
        documented = set(re.findall(r"`([a-z][a-z0-9_]+)`", (SKILLS / "dinoai-agents" / "references" / "tools.md").read_text()))
        for path in (SKILLS / "dinoai-agents" / "assets").glob("*.yml"):
            text = path.read_text(encoding="utf-8")
            block = re.search(r"^tools:\n(?:  .*\n)*?  list:\n((?:    - .*\n)+)", text, re.M)
            if not block:
                continue
            for tool in re.findall(r"^    - ([A-Za-z0-9_*]+)", block.group(1), re.M):
                with self.subTest(agent=path.name, tool=tool):
                    self.assertTrue(tool.startswith("mcp__") or tool in documented)

    def test_skills_reference_scripts_that_exist(self):
        for document in SKILLS.rglob("*.md"):
            for script in re.findall(r"\$KIT[\"}]?/scripts/([A-Za-z0-9_/.-]+\.(?:py|sh))", document.read_text()):
                with self.subTest(document=str(document.relative_to(SKILLS)), script=script):
                    self.assertTrue((PLUGIN / "scripts" / script).is_file())

    def test_router_lists_every_skill(self):
        router = (SKILLS / "paradime-router" / "SKILL.md").read_text()
        rule = (PLUGIN / "rules" / "paradime-data-routing.mdc").read_text()
        for name in EXPECTED_SKILLS - {"paradime-router"}:
            self.assertIn(f"`{name}`", router)
            self.assertIn(f"`{name}`", rule)


class LicenseTests(unittest.TestCase):
    def test_repo_is_apache_and_skills_have_their_own_license(self):
        self.assertIn("Apache License", (REPO / "LICENSE").read_text())
        self.assertIn("Paradime Skills License", (REPO / "LICENSE-SKILLS.md").read_text())

    def test_license_copies_in_the_plugin_match(self):
        # The plugin folder is what gets installed, so the licenses travel with it.
        for name in ("LICENSE", "LICENSE-SKILLS.md"):
            self.assertEqual((PLUGIN / name).read_bytes(), (REPO / name).read_bytes(), name)

    def test_readmes_state_both_licenses(self):
        for readme in (REPO / "README.md", PLUGIN / "README.md"):
            text = readme.read_text()
            self.assertIn("LICENSE-SKILLS.md", text)
            self.assertIn("Apache", text)


class DirectoryRuleTests(unittest.TestCase):
    """What plugin directories refuse or hold for review."""

    def test_plugin_readme_is_long_enough(self):
        self.assertGreaterEqual(len((PLUGIN / "README.md").read_text().split()), 40)

    def test_no_symlinks_or_stray_files(self):
        for path in plugin_files():
            self.assertFalse(path.is_symlink(), path)
            self.assertNotIn(path.name, {".DS_Store", "Thumbs.db"}, path)
            self.assertNotIn(path.suffix, {".pyc", ".zip", ".exe", ".dll", ".so", ".dylib"}, path)

    def test_size_limits(self):
        files = plugin_files()
        self.assertLessEqual(len(files), 512)
        for path in files:
            if path.suffix not in {".png", ".jpg", ".jpeg", ".webp", ".svg", ".woff", ".woff2"}:
                self.assertLessEqual(path.stat().st_size, 256 * 1024, path)

    def test_no_credentials_committed(self):
        for path in repo_files():
            if path.suffix not in TEXT_SUFFIXES:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for pattern in SECRET_PATTERNS:
                self.assertIsNone(pattern.search(text), f"{path} matches {pattern.pattern}")

    def test_plugin_scripts_use_only_the_standard_library(self):
        allowed = {
            "__future__", "argparse", "csv", "dataclasses", "datetime", "io", "json", "os", "pathlib", "re",
            "shutil", "sys", "time", "typing", "urllib",
            # The kit's own modules.
            "paradime_api", "dino_agent", "sql_guard", "dataset", "context", "intents",
        }
        for path in (PLUGIN / "scripts").rglob("*.py"):
            for module in re.findall(r"^(?:from|import)\s+([A-Za-z_][A-Za-z0-9_]*)", path.read_text(), re.M):
                with self.subTest(file=path.name, module=module):
                    self.assertIn(module, allowed)

    def test_shell_scripts_have_unix_line_endings(self):
        for path in list(REPO.glob("*.sh")) + list(PLUGIN.rglob("*.sh")):
            self.assertNotIn(b"\r\n", path.read_bytes(), path)


if __name__ == "__main__":
    unittest.main()
