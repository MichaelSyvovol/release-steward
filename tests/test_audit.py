import json
import subprocess
import sys
from pathlib import Path

import audit

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "audit.py"


def git(root, *args, env=None):
    import os
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                   encoding="utf-8", env={**os.environ, **(env or {})})


def write(root, files):
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content.encode("utf-8"))


def make_repo(tmp_path, files, tags=()):
    write(tmp_path, files)
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "init")
    for i, tag in enumerate(tags):
        git(tmp_path, "tag", "-a", tag, "-m", tag,
            env={"GIT_COMMITTER_DATE": f"2026-01-01T00:00:{i:02d}Z"})
    return tmp_path


def plugin_files(version="0.1.0", manifest_version="0.1.0"):
    return {
        ".claude-plugin/plugin.json": json.dumps({"name": "x", "version": version}),
        ".release-please-manifest.json": json.dumps({".": manifest_version}),
        "CHANGELOG.md": "# Changelog\n\n## [0.1.0](http://u) (2026-12-05)\n",
        "skills/a/SKILL.md": "a",
    }


def codes(findings):
    return [f.code for f in findings]


def test_consistent_plugin_repo_has_no_findings(tmp_path):
    make_repo(tmp_path, plugin_files(), ["x--v0.1.0"])
    assert audit.run_checks(tmp_path) == []


def test_plugin_json_differs_from_manifest(tmp_path):
    make_repo(tmp_path, plugin_files(version="0.2.0"), ["x--v0.1.0"])
    found = audit.run_checks(tmp_path)
    assert codes(found) == ["manifest-mismatch"]
    assert found[0].level == "fail"


def test_monorepo_per_package_versions_match(tmp_path):
    make_repo(tmp_path, {
        ".release-please-manifest.json": json.dumps({"packages/a": "1.0.0", "packages/b": "2.0.0"}),
        "packages/a/package.json": json.dumps({"version": "1.0.0"}),
        "packages/b/package.json": json.dumps({"version": "2.0.0"}),
    })
    assert codes(audit.run_checks(tmp_path)) == ["no-detector"]


def test_monorepo_mismatch_names_the_package(tmp_path):
    make_repo(tmp_path, {
        ".release-please-manifest.json": json.dumps({"packages/a": "1.0.0", "packages/b": "2.0.0"}),
        "packages/a/package.json": json.dumps({"version": "1.0.0"}),
        "packages/b/package.json": json.dumps({"version": "1.0.0"}),
    })
    found = [f for f in audit.run_checks(tmp_path) if f.code == "manifest-mismatch"]
    assert len(found) == 1 and "packages/b" in found[0].message


def test_marketplace_and_pyproject_versions_are_checked(tmp_path):
    make_repo(tmp_path, {
        ".release-please-manifest.json": json.dumps({".": "1.0.0"}),
        ".claude-plugin/marketplace.json": json.dumps({"plugins": [{"name": "x", "version": "1.1.0"}]}),
        "pyproject.toml": '[project]\nname = "p"\nversion = "1.2.0"\n',
    })
    assert codes(audit.run_checks(tmp_path)).count("manifest-mismatch") == 2


def test_no_manifest_skips_manifest_check(tmp_path):
    make_repo(tmp_path, {".claude-plugin/plugin.json": json.dumps({"name": "x", "version": "9.9.9"})})
    assert audit.run_checks(tmp_path) == []


def test_zero_tags_is_not_a_failure(tmp_path):
    files = plugin_files()
    del files["CHANGELOG.md"]
    make_repo(tmp_path, files)
    assert audit.run_checks(tmp_path) == []


def test_tag_mismatch(tmp_path):
    make_repo(tmp_path, plugin_files(), ["x--v0.2.0"])
    assert "tag-mismatch" in codes(audit.run_checks(tmp_path))


def test_manifest_ahead_of_tag_after_release_pr_merge(tmp_path):
    files = {**plugin_files("0.2.0", "0.2.0"),
             "CHANGELOG.md": "# Changelog\n\n## [0.2.0](http://u)\n\n## [0.1.0](http://u)\n"}
    make_repo(tmp_path, files, ["x--v0.1.0"])
    assert audit.run_checks(tmp_path) == []


def test_hand_bump_without_changelog_still_fails(tmp_path):
    make_repo(tmp_path, plugin_files("0.2.0", "0.2.0"), ["x--v0.1.0"])
    assert codes(audit.run_checks(tmp_path)) == ["changelog-missing"]


def test_removed_skill_before_first_release_is_a_finding(tmp_path):
    make_repo(tmp_path, plugin_files())
    git(tmp_path, "tag", "base")
    (tmp_path / "skills/a/SKILL.md").unlink()
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "rm")
    assert codes(audit.run_checks(tmp_path, pr_title="docs: x", base_ref="base")) == ["bump-too-small"]


def test_without_manifest_plugin_version_decides_the_0x_rule(tmp_path):
    files = plugin_files("1.0.0")
    del files[".release-please-manifest.json"]
    make_repo(tmp_path, files)
    git(tmp_path, "tag", "base")
    (tmp_path / "skills/a/SKILL.md").unlink()
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "rm")
    found = audit.run_checks(tmp_path, pr_title="feat: x", base_ref="base")
    assert codes(found) == ["bump-too-small"] and "needs major" in found[0].message


def test_tag_order(tmp_path):
    make_repo(tmp_path, plugin_files(), ["x--v0.1.1", "x--v0.1.0"])
    assert "tag-order" in codes(audit.run_checks(tmp_path))


def test_maintenance_release_on_older_line_is_not_tag_order(tmp_path):
    make_repo(tmp_path, plugin_files(), ["x--v0.1.0", "x--v0.2.0", "x--v0.1.1"])
    assert "tag-order" not in codes(audit.run_checks(tmp_path))


def test_unparseable_tags_are_ignored(tmp_path):
    make_repo(tmp_path, plugin_files(), ["nightly", "x--v0.1.0"])
    assert audit.run_checks(tmp_path) == []


def test_crlf_changelog_heading(tmp_path):
    files = plugin_files()
    files["CHANGELOG.md"] = "# Changelog\r\n\r\n## [0.1.0](http://u) (2026-12-05)\r\n\r\n* x\r\n"
    make_repo(tmp_path, files, ["x--v0.1.0"])
    assert audit.run_checks(tmp_path) == []


def test_changelog_missing_heading(tmp_path):
    files = plugin_files()
    files["CHANGELOG.md"] = "# Changelog\n\n## [0.1.01]\n"
    make_repo(tmp_path, files, ["x--v0.1.0"])
    assert codes(audit.run_checks(tmp_path)) == ["changelog-missing"]


def removed_skill_repo(tmp_path):
    make_repo(tmp_path, plugin_files(), ["x--v0.1.0"])
    (tmp_path / "skills/a/SKILL.md").unlink()
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "rm")
    return tmp_path


def test_bump_too_small(tmp_path):
    root = removed_skill_repo(tmp_path)
    found = audit.run_checks(root, pr_title="docs: x", base_ref="x--v0.1.0")
    assert codes(found) == ["bump-too-small"]


def test_breaking_title_covers_removal(tmp_path):
    root = removed_skill_repo(tmp_path)
    assert audit.run_checks(root, pr_title="feat!: x", base_ref="x--v0.1.0") == []


def test_pre_one_point_zero_removal_needs_only_minor(tmp_path):
    root = removed_skill_repo(tmp_path)
    assert audit.run_checks(root, pr_title="feat: x", base_ref="x--v0.1.0") == []


def test_bad_title_format(tmp_path):
    make_repo(tmp_path, plugin_files(), ["x--v0.1.0"])
    assert codes(audit.run_checks(tmp_path, pr_title="update")) == ["title-format"]


def test_missing_base_ref_fails_cleanly(tmp_path):
    make_repo(tmp_path, plugin_files(), ["x--v0.1.0"])
    found = audit.run_checks(tmp_path, pr_title="feat: x", base_ref="origin/nope")
    assert codes(found) == ["base-ref-missing"] and found[0].level == "fail"


def test_python_library_is_unverified(tmp_path):
    make_repo(tmp_path, {"pyproject.toml": '[project]\nname = "p"\nversion = "1.0.0"\n'})
    found = audit.run_checks(tmp_path, pr_title="feat: x")
    assert [(f.level, f.code) for f in found] == [("unverified", "no-detector")]


def test_vendored_stale(tmp_path):
    files = plugin_files()
    files[".release-steward/VERSION"] = "0.1.0\n"
    make_repo(tmp_path, files, ["x--v0.1.0"])
    found = audit.run_checks(tmp_path, plugin_version="0.2.0")
    assert [(f.level, f.code) for f in found] == [("warn", "vendored-stale")]
    assert audit.run_checks(tmp_path, plugin_version="0.1.0") == []
    assert audit.run_checks(tmp_path) == []


def run_cli(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True,
                          encoding="utf-8")


def test_cli_exit_codes_and_output(tmp_path):
    make_repo(tmp_path, plugin_files(version="0.2.0"), ["x--v0.1.0"])
    bad = run_cli("--root", str(tmp_path), "--dry-run")
    assert bad.returncode == 1 and bad.stdout.startswith("FAIL manifest-mismatch:")
    as_json = json.loads(run_cli("--root", str(tmp_path), "--json").stdout)
    assert as_json[0]["code"] == "manifest-mismatch"


def test_cli_ok(tmp_path):
    make_repo(tmp_path, plugin_files(), ["x--v0.1.0"])
    ok = run_cli("--root", str(tmp_path))
    assert ok.returncode == 0 and ok.stdout.strip() == "OK"


def test_monorepo_with_tags_and_package_changelog(tmp_path):
    files = {
        ".release-please-manifest.json": json.dumps({".": "1.0.0", "packages/a": "2.0.0"}),
        "package.json": json.dumps({"version": "1.0.0"}),
        "packages/a/package.json": json.dumps({"version": "2.0.0"}),
        "CHANGELOG.md": "## 1.0.0\n",
        "packages/a/CHANGELOG.md": "## 2.0.0\n",
    }
    make_repo(tmp_path, files, ["v1.0.0", "a-v2.0.0"])
    assert codes(audit.run_checks(tmp_path)) == ["no-detector"]


def test_single_package_outside_root_reads_its_own_changelog(tmp_path):
    files = {
        ".release-please-manifest.json": json.dumps({"packages/a": "1.0.0"}),
        "packages/a/package.json": json.dumps({"version": "1.0.0"}),
        "packages/a/CHANGELOG.md": "## [1.0.0](u) (2026-12-05)\n",
    }
    make_repo(tmp_path, files, ["a-v1.0.0"])
    assert codes(audit.run_checks(tmp_path)) == ["no-detector"]


def test_unversioned_vendored_copy_is_stale(tmp_path):
    files = plugin_files()
    files[".release-steward/VERSION"] = "unversioned\n"
    make_repo(tmp_path, files, ["x--v0.1.0"])
    found = audit.run_checks(tmp_path, plugin_version="0.2.0")
    assert [(f.level, f.code) for f in found] == [("warn", "vendored-stale")]


def test_release_as_stale_fails_once_tag_exists(tmp_path):
    cfg = {"packages": {".": {"include-component-in-tag": True, "component": "x",
                               "tag-separator": "--", "release-as": "0.1.0"}}}
    files = {**plugin_files(), "CHANGELOG.md": "## 0.1.0\n", "release-please-config.json": json.dumps(cfg)}
    assert "release-as-stale" not in codes(audit.run_checks(make_repo(tmp_path / "a", files)))
    found = audit.run_checks(make_repo(tmp_path / "b", files, tags=["x--v0.1.0"]))
    assert [f.level for f in found if f.code == "release-as-stale"] == ["fail"]


def test_vendored_copies_match_scripts():
    root = Path(__file__).resolve().parent.parent
    for name in ("audit.py", "surface.py", "versions.py"):
        assert (root / ".release-steward" / name).read_bytes() == (root / "scripts" / name).read_bytes(), name


def mono_cfg(**pkgs):
    return json.dumps({"packages": {p: {"include-component-in-tag": True, "component": c} for p, c in pkgs.items()}})


def test_monorepo_tags_checked_per_package(tmp_path):
    files = {
        ".release-please-manifest.json": json.dumps({"packages/a": "1.0.0", "packages/b": "2.0.0"}),
        "release-please-config.json": mono_cfg(**{"packages/a": "a", "packages/b": "b"}),
        "packages/a/package.json": json.dumps({"version": "1.0.0"}),
        "packages/b/package.json": json.dumps({"version": "2.0.0"}),
        "packages/a/CHANGELOG.md": "## 1.0.0\n",
        "packages/b/CHANGELOG.md": "## 2.0.0\n",
    }
    make_repo(tmp_path / "ok", files, ["a-v1.0.0", "b-v2.0.0", "other-v9.0.0"])
    assert codes(audit.run_checks(tmp_path / "ok")) == ["no-detector"]
    make_repo(tmp_path / "bad", {**files, "packages/b/CHANGELOG.md": "## 1.0.0\n"}, ["a-v1.1.0", "b-v2.0.0"])
    found = [f for f in audit.run_checks(tmp_path / "bad") if f.level == "fail"]
    assert [(f.code, f.message.split(":")[0].split()[0]) for f in found] == [
        ("tag-mismatch", "packages/a"), ("changelog-missing", "packages/b/CHANGELOG.md")]


def test_root_package_ignores_component_tags(tmp_path):
    files = {**plugin_files(), "release-please-config.json": json.dumps(
        {"packages": {".": {"include-component-in-tag": True, "component": "x", "tag-separator": "--"}}})}
    make_repo(tmp_path, files, ["x--v0.1.0", "v5.0.0", "y--v3.0.0"])
    assert audit.run_checks(tmp_path) == []


def test_invalid_semver_tags_and_manifest_are_skipped(tmp_path):
    make_repo(tmp_path, plugin_files(), ["x--v0.1.0", "x--v01.0.0"])
    assert audit.run_checks(tmp_path) == []
    make_repo(tmp_path / "b", plugin_files("0.1", "0.1"), ["x--v0.1.0"])
    assert "tag-mismatch" not in codes(audit.run_checks(tmp_path / "b"))


def test_marketplace_compares_only_own_entry(tmp_path):
    make_repo(tmp_path, {
        ".release-please-manifest.json": json.dumps({".": "1.0.0"}),
        ".claude-plugin/plugin.json": json.dumps({"name": "x", "version": "1.0.0"}),
        ".claude-plugin/marketplace.json": json.dumps({"plugins": [
            {"name": "x", "version": "1.0.0"}, {"name": "other", "version": "3.0.0"}]}),
    })
    assert "manifest-mismatch" not in codes(audit.run_checks(tmp_path))


def test_pyproject_single_quoted_version_without_tomllib(tmp_path, monkeypatch):
    import builtins
    real_import = builtins.__import__
    monkeypatch.setattr(builtins, "__import__",
                        lambda n, *a, **k: (_ for _ in ()).throw(ImportError) if n == "tomllib" else real_import(n, *a, **k))
    p = tmp_path / "pyproject.toml"
    p.write_text("[project]\nname = 'p'\nversion = '1.2.0'\n", encoding="utf-8")
    assert audit._pyproject_version(p) == "1.2.0"


def test_base_ref_without_git_fails_cleanly(tmp_path, monkeypatch):
    make_repo(tmp_path, plugin_files(), ["x--v0.1.0"])
    monkeypatch.setattr(audit, "_git", lambda root, *args: None)
    found = audit.run_checks(tmp_path, pr_title="feat: x", base_ref="main")
    assert codes(found) == ["base-ref-missing"]


def test_base_ref_starting_with_dash_is_rejected(tmp_path):
    make_repo(tmp_path, plugin_files(), ["x--v0.1.0"])
    found = audit.run_checks(tmp_path, pr_title="feat: x", base_ref="--all")
    assert codes(found) == ["base-ref-missing"] and "starts with '-'" in found[0].message


def subfolder_files(version="0.1.0"):
    """Plugin in plugin/, named by the root marketplace; release-please updates its plugin.json."""
    return {
        ".claude-plugin/marketplace.json": json.dumps({"plugins": [{"name": "x", "source": "./plugin"}]}),
        "plugin/.claude-plugin/plugin.json": json.dumps({"name": "x", "version": version}),
        "plugin/skills/a/SKILL.md": "a",
        ".release-please-manifest.json": json.dumps({".": "0.1.0"}),
        "release-please-config.json": json.dumps({"packages": {".": {
            "extra-files": [{"type": "json", "path": "plugin/.claude-plugin/plugin.json", "jsonpath": "$.version"}],
            "include-component-in-tag": True, "component": "x", "tag-separator": "--"}}}),
        "CHANGELOG.md": "# Changelog\n\n## [0.1.0](http://u) (2026-12-05)\n",
    }


def test_plugin_subfolder_version_is_checked(tmp_path):
    make_repo(tmp_path, subfolder_files(version="0.2.0"), ["x--v0.1.0"])
    found = audit.run_checks(tmp_path)
    assert codes(found) == ["manifest-mismatch"] and "plugin/.claude-plugin/plugin.json" in found[0].message


def test_plugin_subfolder_surface_is_detected(tmp_path):
    make_repo(tmp_path, subfolder_files(), ["x--v0.1.0"])
    assert audit.run_checks(tmp_path, pr_title="docs: x", base_ref="x--v0.1.0") == []
    (tmp_path / "plugin/skills/a/SKILL.md").unlink()
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "rm")
    assert codes(audit.run_checks(tmp_path, pr_title="docs: x", base_ref="x--v0.1.0")) == ["bump-too-small"]
