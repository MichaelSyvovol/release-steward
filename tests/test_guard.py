import io
import json
import os
import subprocess
from pathlib import Path

import pytest

import guard

CASES = json.loads((Path(__file__).parent / "payloads" / "cases.json").read_text(encoding="utf-8"))
FILES = {
    ".claude-plugin/plugin.json": '{\n  "description": "a",\n  "version": "0.1.0"\n}\n',
    ".release-please-manifest.json": '{".": "0.1.0"}',
    "pyproject.toml": '[project]\nname = "x"\nversion = "0.1.0"\n',
    "tests/fixtures/x/package.json": '{"version": "0.1.0"}',
    "CHANGELOG.md": "# Changelog\n\nintro text\n\n## [0.1.0] - 2026-01-01\n\n- first thing\n",
}


def make_repo(root, adopted=True):
    (root / ".git").mkdir()
    if adopted:
        (root / "release-please-config.json").write_text("{}", encoding="utf-8")
        adr = root / "docs" / "adr"
        adr.mkdir(parents=True)
        (adr / "0001-versioning-scheme.md").write_text("x", encoding="utf-8")
    for name, text in FILES.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def event(case, root):
    return {"tool_name": case["tool_name"], "tool_input": case["tool_input"], "cwd": str(root)}


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_adopted_repo(case, tmp_path):
    make_repo(tmp_path)
    result = guard.decide(event(case, tmp_path), tmp_path)
    if case["deny"]:
        out = result["hookSpecificOutput"]
        assert out["permissionDecision"] == "deny"
        assert "release-steward:release" in out["permissionDecisionReason"]
    else:
        assert result is None


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_not_adopted_passes(case, tmp_path):
    make_repo(tmp_path, adopted=False)
    assert guard.decide(event(case, tmp_path), tmp_path) is None


def test_adr_only_passes(tmp_path):
    make_repo(tmp_path)
    (tmp_path / "release-please-config.json").unlink()
    case = CASES[0]
    assert guard.decide(event(case, tmp_path), tmp_path) is None


def test_subdir_cwd_and_relative_path(tmp_path):
    make_repo(tmp_path)
    sub = tmp_path / "src"
    sub.mkdir()
    ev = {"tool_name": "Write", "cwd": str(sub),
          "tool_input": {"file_path": "../.release-please-manifest.json", "content": "{}"}}
    assert guard.decide(ev, sub)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_write_changelog_new_section_denied_same_released_ok(tmp_path):
    make_repo(tmp_path)
    same = FILES["CHANGELOG.md"].replace("intro text", "other intro")
    ev = {"tool_name": "Write", "tool_input": {"file_path": "CHANGELOG.md", "content": same}}
    assert guard.decide(ev, tmp_path) is None
    ev["tool_input"]["content"] = same.replace("first thing", "changed")
    assert guard.decide(ev, tmp_path) is not None


def test_main_invalid_stdin(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert guard.main() == 0
    assert json.loads(capsys.readouterr().out)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_main_silent_and_deny(monkeypatch, capsys, tmp_path):
    make_repo(tmp_path)
    ev = {"tool_name": "Bash", "tool_input": {"command": "git tag v1"}, "cwd": str(tmp_path)}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(ev)))
    assert guard.main() == 0
    assert "deny" in capsys.readouterr().out
    ev["tool_input"]["command"] = "git status"
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(ev)))
    assert guard.main() == 0
    assert capsys.readouterr().out == ""


def run(root, tool, **tool_input):
    return guard.decide({"tool_name": tool, "tool_input": tool_input, "cwd": str(root)}, root)


@pytest.mark.parametrize("path,old,new", [
    (".claude-plugin/plugin.json", "0.1.0", "0.2.0"),
    ("pyproject.toml", '"0.1.0"', '"0.2.0"'),
])
def test_bare_version_value_denied(tmp_path, path, old, new):
    make_repo(tmp_path)
    assert run(tmp_path, "Edit", file_path=path, old_string=old, new_string=new)
    assert run(tmp_path, "MultiEdit", file_path=path, edits=[{"old_string": old, "new_string": new}])


def test_changelog_boundary_edit_denied_header_anchor_allowed(tmp_path):
    make_repo(tmp_path)
    H = "text\n\n## [0.1.0] - 2026-01-01\n\n"
    assert run(tmp_path, "Edit", file_path="CHANGELOG.md", old_string=H + "- first", new_string=H + "- changed")
    assert run(tmp_path, "Edit", file_path="CHANGELOG.md", old_string="text\n\n## [0.1.0]",
               new_string="text\n\n## [0.1.1]")
    assert run(tmp_path, "Edit", file_path="CHANGELOG.md", old_string="intro text\n\n## [0.1.0]",
               new_string="intro text\n\nnotes\n\n## [0.1.0]") is None


@pytest.mark.parametrize("cmd", [
    "git push origin tag v1.0.0", "git -c k=v tag v1", "git --no-pager tag v1",
    "git push --mirror",
])
def test_more_tag_forms_denied(tmp_path, cmd):
    make_repo(tmp_path)
    assert run(tmp_path, "Bash", command=cmd)


def test_fixture_package_json_editable(tmp_path):
    make_repo(tmp_path)
    assert run(tmp_path, "Edit", file_path="tests/fixtures/x/package.json",
               old_string='"0.1.0"', new_string='"0.2.0"') is None


def test_adr_in_docs_decisions_activates(tmp_path):
    make_repo(tmp_path, adopted=False)
    (tmp_path / "release-please-config.json").write_text("{}", encoding="utf-8")
    adr = tmp_path / "docs" / "decisions"
    adr.mkdir(parents=True)
    (adr / "0003-versioning-scheme.md").write_text("x", encoding="utf-8")
    assert guard.adopted(tmp_path)


def test_hook_tries_python3_then_python():
    hooks = json.loads((Path(__file__).parent.parent / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    cmd = hooks["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    assert cmd == ('python3 "${CLAUDE_PLUGIN_ROOT}/scripts/guard.py" || '
                   'python "${CLAUDE_PLUGIN_ROOT}/scripts/guard.py"')


def test_root_from_target_file_when_cwd_is_parent(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    make_repo(repo)
    ev = {"tool_name": "Edit", "cwd": str(tmp_path), "tool_input": {
        "file_path": str(repo / ".claude-plugin" / "plugin.json"),
        "old_string": '"0.1.0"', "new_string": '"0.2.0"'}}
    assert guard.decide(ev, tmp_path)


def test_relative_cwd_walks_parents(tmp_path, monkeypatch):
    make_repo(tmp_path)
    sub = tmp_path / "src"
    sub.mkdir()
    monkeypatch.chdir(sub)
    assert guard.decide({"tool_name": "Bash", "tool_input": {"command": "git tag v1"}, "cwd": "."}, Path("."))


def test_json_reformat_allowed_version_change_denied(tmp_path):
    make_repo(tmp_path)
    p = ".claude-plugin/plugin.json"
    assert run(tmp_path, "Write", file_path=p, content='{"description":"a","version":"0.1.0"}') is None
    assert run(tmp_path, "Write", file_path=p, content='{"description":"a","version":"0.2.0"}')


def test_unparsable_json_falls_back_to_regex(tmp_path):
    make_repo(tmp_path)
    p = tmp_path / "package.json"
    p.write_text('{"version": "0.1.0",}', encoding="utf-8")
    assert run(tmp_path, "Edit", file_path="package.json", old_string="0.1.0", new_string="0.2.0")


CARGO = '[package]\nname = "x"\nversion = "0.1.0"\n\n[dependencies.serde]\nversion = "1.0"\n'


@pytest.mark.parametrize("no_tomllib", [False, True])
def test_toml_tables(tmp_path, monkeypatch, no_tomllib):
    if no_tomllib:
        monkeypatch.setattr(guard, "tomllib", None)
    make_repo(tmp_path)
    (tmp_path / "Cargo.toml").write_text(CARGO, encoding="utf-8")
    assert run(tmp_path, "Edit", file_path="Cargo.toml", old_string='version = "1.0"',
               new_string='version = "1.1"') is None
    assert run(tmp_path, "Edit", file_path="Cargo.toml", old_string='version = "0.1.0"',
               new_string='version  =  "0.1.0"') is None
    assert run(tmp_path, "Edit", file_path="Cargo.toml", old_string='version = "0.1.0"',
               new_string='version = "0.2.0"')
    poetry = '[tool.poetry]\nname = "x"\nversion = "0.1.0"\n'
    (tmp_path / "pyproject.toml").write_text(poetry, encoding="utf-8")
    assert run(tmp_path, "Edit", file_path="pyproject.toml", old_string="0.1.0", new_string="0.2.0")


def test_write_creating_version_file(tmp_path):
    make_repo(tmp_path)
    assert run(tmp_path, "Write", file_path="Cargo.toml", content=CARGO)
    assert run(tmp_path, "Write", file_path="package.json", content='{"version": "1.0.0"}')
    assert run(tmp_path, "Write", file_path="package.json", content='{"name": "x"}') is None


@pytest.mark.parametrize("key", ["./pkg", "pkg/"])
def test_manifest_keys_normalised(tmp_path, key):
    make_repo(tmp_path)
    (tmp_path / ".release-please-manifest.json").write_text(json.dumps({".": "0.1.0", key: "1.0.0"}), encoding="utf-8")
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "package.json").write_text('{"version": "1.0.0"}', encoding="utf-8")
    assert run(tmp_path, "Edit", file_path="pkg/package.json", old_string="1.0.0", new_string="1.1.0")


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)


def test_push_existing_local_tag_denied(tmp_path):
    make_repo(tmp_path)
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "init")
    git(tmp_path, "tag", "v1.0.0")
    assert run(tmp_path, "Bash", command="git push origin v1.0.0")
    assert run(tmp_path, "Bash", command="git push origin +v1.0.0:refs/heads/x")
    assert run(tmp_path, "Bash", command="git push origin v2.0.0") is None


def test_tag_delete_reason(tmp_path):
    make_repo(tmp_path)
    reason = run(tmp_path, "Bash", command="git tag --delete v1")["hookSpecificOutput"]["permissionDecisionReason"]
    assert "deleting a git tag by hand" in reason


def test_crlf_normalised(tmp_path):
    make_repo(tmp_path)
    crlf = FILES["CHANGELOG.md"].replace("\n", "\r\n")
    assert run(tmp_path, "Write", file_path="CHANGELOG.md", content=crlf) is None
    assert run(tmp_path, "Edit", file_path="pyproject.toml", old_string='name = "x"\r\nversion = "0.1.0"',
               new_string='name = "x"\r\nversion = "0.2.0"')


def test_changelog_non_version_heading_is_not_released(tmp_path):
    make_repo(tmp_path)
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## 2026 Roadmap\n\n- plan\n\n## [0.1.0] - 2026-01-01\n\n- first\n", encoding="utf-8")
    assert run(tmp_path, "Edit", file_path="CHANGELOG.md", old_string="- plan", new_string="- new plan") is None
    assert run(tmp_path, "Edit", file_path="CHANGELOG.md", old_string="- first", new_string="- edited")


def test_symlink_uses_resolved_name(tmp_path):
    make_repo(tmp_path)
    (tmp_path / "package.json").write_text('{"version": "0.1.0"}', encoding="utf-8")
    try:
        os.symlink(tmp_path / "package.json", tmp_path / "link.json")
    except OSError:
        pytest.skip("symlinks not permitted")
    assert run(tmp_path, "Edit", file_path="link.json", old_string="0.1.0", new_string="0.2.0")


def test_import_failure_denies_with_exit_0(tmp_path):
    import shutil
    import sys
    script = tmp_path / "guard.py"
    shutil.copy(Path(guard.__file__), script)  # no detect.py next to it
    r = subprocess.run([sys.executable, str(script)], input="{}", capture_output=True, encoding="utf-8")
    assert r.returncode == 0
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny" and "ModuleNotFoundError" in out["permissionDecisionReason"]
    assert "guard crashed" in r.stderr


@pytest.mark.parametrize("cmd,denied", [
    ("git tag --sort=refname v9.9.9", True),
    ("git tag --column v1", True),
    ("git tag --color v1", True),
    ("git tag --format x v1", True),
    ("git tag --sort=refname -l", False),
    ("git tag --contains HEAD", False),
])
def test_tag_formatting_options_do_not_make_a_read(tmp_path, cmd, denied):
    make_repo(tmp_path)
    assert bool(run(tmp_path, "Bash", command=cmd)) is denied


def test_push_deleting_remote_tag_denied(tmp_path):
    make_repo(tmp_path)
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "init")
    git(tmp_path, "tag", "v1.0.0")
    assert run(tmp_path, "Bash", command="git push origin :v1.0.0")
    assert run(tmp_path, "Bash", command="git push origin --delete v1.0.0")
    assert run(tmp_path, "Bash", command="git push origin :refs/tags/v2.0.0")
    assert run(tmp_path, "Bash", command="git push origin :old-branch") is None


def test_plugin_subfolder_version_denied_via_extra_files(tmp_path):
    make_repo(tmp_path)
    (tmp_path / "release-please-config.json").write_text(json.dumps({"packages": {".": {"extra-files": [
        {"type": "json", "path": "plugin/.claude-plugin/plugin.json", "jsonpath": "$.version"}]}}}), encoding="utf-8")
    p = tmp_path / "plugin" / ".claude-plugin" / "plugin.json"
    p.parent.mkdir(parents=True)
    p.write_text('{"name": "x", "version": "0.1.0"}', encoding="utf-8")
    rel = "plugin/.claude-plugin/plugin.json"
    assert run(tmp_path, "Edit", file_path=rel, old_string="0.1.0", new_string="0.2.0")
    assert run(tmp_path, "Edit", file_path=rel, old_string='"x"', new_string='"y"') is None
