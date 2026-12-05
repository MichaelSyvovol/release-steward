import io
import json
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
    assert guard.main() == 2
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
    "git push --mirror", "git push origin v1.0.0",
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
