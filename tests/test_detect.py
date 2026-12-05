import json
import subprocess
import sys
from datetime import date
from pathlib import Path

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


def test_subfolder_manifests_count_and_skipped_dirs(tmp_path):
    write(tmp_path, {
        "packages/a/pyproject.toml": '[project]\nname = "a"\nversion = "1.0.0"\n',
        "packages/b/Cargo.toml": '[package]\nname = "b"\nversion = "2.0.0"\n',
        "node_modules/dep/package.json": json.dumps({"name": "dep", "version": "9.9.9"}),
        ".git/package.json": "{}",
        "api/openapi.yaml": "openapi: 3.1.0\n",
        "db/migrations/0001.sql": "",
        ".github/workflows/ci.yml": "on: push\n",
    })
    facts = detect(tmp_path)
    assert {(m["path"], m["version"]) for m in facts["manifests"]} == {
        ("packages/a/pyproject.toml", "1.0.0"), ("packages/b/Cargo.toml", "2.0.0")}
    assert facts["workspaces"] is True
    assert facts["surfaces"] == ["db-migrations", "openapi"]
    assert facts["ci"] == [".github/workflows/ci.yml"]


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
