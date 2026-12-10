import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from detect import detect, references_stale

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "detect.py"


def write(root, files):
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")


def kinds(facts):
    return {m["kind"]: m for m in facts["manifests"]}


def test_plugin_without_version(tmp_path):
    write(tmp_path, {".claude-plugin/plugin.json": json.dumps({"name": "x"}),
                     "docs/adr/0001-x.md": "x"})
    facts = detect(tmp_path)
    m = kinds(facts)["claude-plugin"]
    assert (m["path"], m["name"], m["version"]) == (".claude-plugin/plugin.json", "x", None)
    assert facts["workspaces"] is False
    assert facts["has_git"] is False and facts["tags"] == []
    assert facts["adr_dir"] == "docs/adr"


def test_unity_bundle_version(tmp_path):
    write(tmp_path, {"ProjectSettings/ProjectSettings.asset":
                     "PlayerSettings:\n  productName: Game\n  bundleVersion: 1.2\n"})
    m = kinds(detect(tmp_path))["unity"]
    assert (m["name"], m["version"]) == ("Game", "1.2")


def test_pnpm_workspace(tmp_path):
    write(tmp_path, {"package.json": json.dumps({"name": "root", "private": True}),
                     "pnpm-workspace.yaml": "packages:\n  - packages/*\n"})
    facts = detect(tmp_path)
    assert facts["workspaces"] is True
    assert kinds(facts)["package-json"]["private"] is True


def test_subfolder_manifests_alone_are_not_workspaces(tmp_path):
    write(tmp_path, {
        "packages/a/pyproject.toml": '[project]\nname = "a"\nversion = "1.0.0"\n',
        "packages/b/Cargo.toml": '[package]\nname = "b"\nversion = "2.0.0"\n',
        "node_modules/dep/package.json": json.dumps({"name": "dep", "version": "9.9.9"}),
        ".git/package.json": "{}",
        "build/package.json": "{}",
        "vendor/x/go.mod": "module x\n",
        "api/openapi.yaml": "openapi: 3.1.0\n",
        "db/migrations/0001.sql": "",
        ".github/workflows/ci.yml": "on: push\n",
    })
    facts = detect(tmp_path)
    assert {(m["path"], m["version"]) for m in facts["manifests"]} == {
        ("packages/a/pyproject.toml", "1.0.0"), ("packages/b/Cargo.toml", "2.0.0")}
    assert facts["workspaces"] is False
    assert facts["surfaces"] == ["db-migrations", "openapi"]
    assert facts["ci"] == [".github/workflows/ci.yml"]


UNITY = {"ProjectSettings/ProjectSettings.asset": "  bundleVersion: 1.0\n"}


def test_unity_with_embedded_upm_packages_is_one_project(tmp_path):
    write(tmp_path, {**UNITY, "Packages/a/package.json": json.dumps({"name": "a"}),
                     "Packages/b/package.json": json.dumps({"name": "b"})})
    assert detect(tmp_path)["workspaces"] is False


def test_unity_with_cocoapods_is_one_project(tmp_path):
    write(tmp_path, {**UNITY, "Assets/x/package.json": json.dumps({"name": "x"}),
                     "Pods/Pods.xcodeproj/project.pbxproj": "MARKETING_VERSION = 9.9;"})
    facts = detect(tmp_path)
    assert facts["workspaces"] is False
    assert "xcode" not in kinds(facts)


@pytest.mark.parametrize("files", [
    {"package.json": json.dumps({"name": "r", "workspaces": ["packages/*"]})},
    {"Cargo.toml": "[workspace]\nmembers = []\n"},
    {"go.work": "go 1.22\n\nuse ./a\n"},
    {".release-please-manifest.json": json.dumps({"a": "1.0.0", "b": "2.0.0"})},
])
def test_explicit_workspace_signals(tmp_path, files):
    write(tmp_path, files)
    assert detect(tmp_path)["workspaces"] is True


def test_single_entry_release_manifest_is_not_workspace(tmp_path):
    write(tmp_path, {".release-please-manifest.json": json.dumps({".": "1.0.0"})})
    assert detect(tmp_path)["workspaces"] is False


def test_git_tags(tmp_path):
    write(tmp_path, {"go.mod": "module example.com/m\n\ngo 1.22\n"})
    for args in (["init", "-q"], ["add", "-A"],
                 ["-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-qm", "i"],
                 ["tag", "v0.1.0"]):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)
    facts = detect(tmp_path)
    assert facts["has_git"] is True and facts["tags"] == ["v0.1.0"]
    assert kinds(facts)["go-mod"]["name"] == "example.com/m"


def test_cli_prints_json(tmp_path):
    write(tmp_path, {"package.json": json.dumps({"name": "n", "version": "1.0.0"})})
    out = subprocess.run([sys.executable, str(SCRIPT), "--root", str(tmp_path)],
                         capture_output=True, encoding="utf-8", check=True).stdout
    assert json.loads(out)["manifests"][0]["version"] == "1.0.0"


def test_references_stale(tmp_path):
    write(tmp_path, {"references/old.md": "verified: 2025-01-01\n",
                     "references/new.md": "verified: 2026-12-05\n",
                     "references/none.md": "no date\n"})
    assert references_stale(tmp_path, date(2026, 12, 5)) == ["references/none.md",
                                                             "references/old.md"]


def test_cli_stale_references_checks_the_plugin_references():
    out = subprocess.run([sys.executable, str(SCRIPT), "--stale-references"],
                         capture_output=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == references_stale(SCRIPT.parent.parent, date.today())


def test_fixture_folders_are_not_project_manifests(tmp_path):
    write(tmp_path, {".claude-plugin/plugin.json": json.dumps({"name": "x"}),
                     "tests/fixtures/app/package.json": json.dumps({"name": "app", "version": "1.0.0"})})
    assert [m["path"] for m in detect(tmp_path)["manifests"]] == [".claude-plugin/plugin.json"]


def test_real_package_named_fixtures_is_detected(tmp_path):
    write(tmp_path, {"packages/fixtures/package.json": json.dumps({"name": "fx"})})
    assert [m["path"] for m in detect(tmp_path)["manifests"]] == ["packages/fixtures/package.json"]


def test_plugin_dir(tmp_path):
    assert detect(tmp_path)["plugin_dir"] is None
    (tmp_path / ".claude-plugin").mkdir()
    (tmp_path / ".claude-plugin/marketplace.json").write_text('{"plugins": [{"name": "x", "source": "./plugin"}]}')
    assert detect(tmp_path)["plugin_dir"] is None  # source folder has no plugin.json
    (tmp_path / "plugin/.claude-plugin").mkdir(parents=True)
    (tmp_path / "plugin/.claude-plugin/plugin.json").write_text('{"name": "x"}')
    assert detect(tmp_path)["plugin_dir"] == "plugin"
    (tmp_path / ".claude-plugin/plugin.json").write_text('{"name": "x"}')
    assert detect(tmp_path)["plugin_dir"] == "."
