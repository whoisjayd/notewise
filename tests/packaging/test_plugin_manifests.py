"""The plugin, marketplace and registry manifests stay valid and in step."""

import json
import re
import tomllib
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugin"
SKILL = PLUGIN / "skills" / "video-notes"
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
VERSION = PROJECT["project"]["version"]
NAME = PROJECT["project"]["name"]
TOOLS = {
    "get_video",
    "get_transcript",
    "get_outline",
    "import_transcript",
    "save_note",
    "finalize_note",
    "read_note",
    "edit_note",
    "export_note",
    "open_job",
    "get_job",
}
# Agent Plugins 1.0 and Agent Skills name rule: no leading, trailing or double hyphen.
NAME_RULE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SERVER_ARGS = ["--from", f"{NAME}=={VERSION}", NAME, "mcp"]


def load(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    block = text[4 : text.index("\n---\n", 4)]
    pairs = (line.split(": ", 1) for line in block.splitlines())
    return dict(pairs)


@pytest.mark.parametrize(
    "path", ["plugin/plugin.json", "plugin/.claude-plugin/plugin.json"]
)
def test_plugin_manifest_matches_the_package(path):
    manifest = load(path)
    assert manifest["name"] == NAME
    assert manifest["version"] == VERSION
    assert manifest["description"]


def test_portable_manifest_uses_only_agent_plugins_fields():
    manifest = load("plugin/plugin.json")
    allowed = {"$schema", "name", "version", "description", "author", "homepage"}
    allowed |= {"repository", "license", "keywords", "extensions"}
    assert set(manifest) <= allowed
    assert set(manifest["author"]) <= {"name", "email", "url"}
    assert manifest["$schema"] == (
        "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    )


def test_portable_mcp_config_starts_the_pinned_server():
    config = load("plugin/mcp.json")
    assert set(config) == {"$schema", "mcpServers"}
    assert config["$schema"] == (
        "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"
    )
    assert config["mcpServers"] == {
        NAME: {"type": "stdio", "command": "uvx", "args": SERVER_ARGS}
    }


def test_claude_mcp_config_starts_the_pinned_server():
    config = load("plugin/.mcp.json")
    assert config["mcpServers"] == {NAME: {"command": "uvx", "args": SERVER_ARGS}}


def test_marketplace_points_at_the_plugin_folder():
    marketplace = load(".claude-plugin/marketplace.json")
    assert NAME_RULE.fullmatch(marketplace["name"])
    assert marketplace["owner"]["name"]
    [entry] = marketplace["plugins"]
    assert entry["name"] == NAME
    assert entry["source"] == "./plugin"
    assert (ROOT / entry["source"] / ".claude-plugin" / "plugin.json").is_file()
    assert entry.get("version", VERSION) == VERSION


def test_registry_entry_matches_the_package():
    server = load("server.json")
    assert server["name"] == f"io.github.whoisjayd/{NAME}"
    assert server["version"] == VERSION
    assert 1 <= len(server["description"]) <= 100
    [package] = server["packages"]
    assert package["registryType"] == "pypi"
    assert package["identifier"] == NAME
    assert package["version"] == VERSION
    assert package["transport"] == {"type": "stdio"}
    assert package["packageArguments"] == [{"type": "positional", "value": "mcp"}]


def test_every_pinned_requirement_in_the_plugin_uses_the_package_version():
    pins = [
        pin
        for path in PLUGIN.rglob("*")
        if path.suffix in {".json", ".md"}
        for pin in re.findall(rf"{NAME}==([\w.-]+)", path.read_text(encoding="utf-8"))
    ]
    assert pins
    assert set(pins) == {VERSION}


def test_skill_frontmatter_follows_the_agent_skills_spec():
    fields = frontmatter(SKILL / "SKILL.md")
    optional = {"license", "compatibility", "metadata", "allowed-tools"}
    assert {"name", "description"} <= set(fields) <= {"name", "description"} | optional
    assert fields["name"] == SKILL.name
    assert NAME_RULE.fullmatch(fields["name"])
    assert len(fields["name"]) <= 64
    assert 0 < len(fields["description"]) <= 1024
    assert len(fields.get("compatibility", "")) <= 500
    # An unquoted ": " would make the YAML invalid for real parsers.
    assert not any(": " in value for value in fields.values())
    assert "Use when" in fields["description"]
    assert "Do not use" in fields["description"]


def test_skill_is_short_and_its_references_exist():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert len(text.splitlines()) < 200
    linked = set(re.findall(r"\]\((references/[\w-]+\.md)\)", text))
    present = {f"references/{path.name}" for path in SKILL.glob("references/*.md")}
    assert linked == present


def test_eval_cases_have_a_prompt_and_graders():
    cases = [path.parent for path in (PLUGIN / "evals").glob("*/prompt.md")]
    assert cases
    for case in cases:
        fields = frontmatter(case / "prompt.md")
        assert not any(": " in value for value in fields.values()), case.name
        assert list(case.glob("graders/*.md")), case.name


def test_eval_mocks_only_cover_real_tools():
    mocks = list((PLUGIN / "evals").rglob("mocks/*/*.md"))
    assert mocks
    assert {path.parent.name for path in mocks} == {NAME}
    assert {path.stem for path in mocks} <= TOOLS


def test_shipped_files_use_lf_line_endings():
    paths = [ROOT / "server.json", ROOT / ".claude-plugin" / "marketplace.json"]
    paths += [
        path
        for path in PLUGIN.rglob("*")
        if path.is_file() and "results" not in path.parts
    ]
    assert not [path.name for path in paths if b"\r\n" in path.read_bytes()]
