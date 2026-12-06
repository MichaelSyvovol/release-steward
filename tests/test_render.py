from pathlib import Path

import pytest

from detect import detect
from recommend import recommend
import shutil

from render import config, main, manifest, old_format_tag, write

FIX = Path(__file__).resolve().parent / "fixtures"


def rec_of(name):
    return recommend(detect(FIX / name))


def test_plugin_config():
    c = config(rec_of("claude-plugin"), "demo")
    pkg = c["packages"]["."]
    assert c["bump-minor-pre-major"] is True and c["release-type"] == "simple"
    assert {"type": "json", "path": ".claude-plugin/plugin.json", "jsonpath": "$.version"} in pkg["extra-files"]
    assert pkg["include-component-in-tag"] is True and pkg["component"] == "demo" and pkg["tag-separator"] == "--"


def test_plain_config_has_no_component():
    pkg = config(rec_of("npm-app"), "x")["packages"]["."]
    assert pkg["include-component-in-tag"] is False and "component" not in pkg


def test_monorepo_config_and_manifest():
    rec = rec_of("monorepo")
    c = config(rec, "m")
    assert set(c["packages"]) == {p["path"] for p in rec["packages"]}
    for p in rec["packages"]:
        e = c["packages"][p["path"]]
        assert e["component"] == p["name"] and e["release-type"] == p["release_type"]
        assert ("tag-separator" in e) == (p["tag_format"] == "{name}--v{version}")
    assert set(manifest(rec)) == set(c["packages"])


def test_manifest_single_and_none():
    rec = {**rec_of("claude-plugin"), "start_version": None}
    with pytest.raises(ValueError):
        manifest(rec)
    assert manifest(rec, current="1.2.3") == {".": "1.2.3"}
    assert manifest({**rec, "start_version": "0.1.0"}, current="2.0.0") == {".": "2.0.0"}


def test_write(tmp_path):
    paths = write({**rec_of("npm-app"), "start_version": "0.1.0"}, "x", tmp_path)
    assert all(p.exists() for p in paths) and len(paths) == 2


def test_cli_dry_run_writes_nothing(tmp_path, capsys):
    shutil.copytree(FIX / "npm-app", tmp_path / "app")
    before = sorted(p for p in tmp_path.rglob("*"))
    assert main(["--root", str(tmp_path / "app"), "--current", "1.0.0", "--dry-run"]) == 0
    assert sorted(p for p in tmp_path.rglob("*")) == before
    assert "release-type" in capsys.readouterr().out


def test_first_adoption_pins_release_as():
    pkg = config(rec_of("claude-plugin"), "demo", "0.1.0")["packages"]["."]
    assert pkg["release-as"] == "0.1.0"


def test_existing_tag_means_no_release_as():
    pkg = config(rec_of("claude-plugin"), "demo", "0.1.0", ["demo--v0.1.0"])["packages"]["."]
    assert "release-as" not in pkg


def test_tag_in_older_format_means_no_release_as():
    pkg = config(rec_of("claude-plugin"), "career-hunter", "0.2.0", ["v0.1.0", "v0.2.0"])["packages"]["."]
    assert "release-as" not in pkg


def test_monorepo_release_as_only_for_untagged_packages():
    rec = rec_of("monorepo")
    first = rec["packages"][0]
    tag = first["tag_format"].replace("{name}", first["name"]).replace("{version}", "0.1.0")
    c = config(rec, "m", None, [tag])["packages"]
    assert "release-as" not in c[first["path"]]
    assert all(c[p["path"]]["release-as"] == "0.1.0" for p in rec["packages"][1:])


def test_tag_in_older_format_sets_bootstrap_sha():
    rec = rec_of("claude-plugin")
    c = config(rec, "career-hunter", "0.2.0", ["v0.1.0", "v0.2.0"], bootstrap_sha="abc123")
    assert c["bootstrap-sha"] == "abc123" and "release-as" not in c["packages"]["."]
    assert "bootstrap-sha" not in config(rec, "career-hunter", "0.2.0", ["career-hunter--v0.2.0", "v0.2.0"],
                                         bootstrap_sha="abc123")


def test_old_format_tag():
    rec = rec_of("claude-plugin")
    assert old_format_tag(rec, "ch", "0.2.0", ["v0.2.0"]) == "v0.2.0"
    assert old_format_tag(rec, "ch", "0.2.0", ["ch--v0.2.0", "v0.2.0"]) is None
    assert old_format_tag(rec, "ch", "0.2.0", ["v0.1.0"]) is None


def test_cli_resolves_bootstrap_sha_from_old_tag(tmp_path, capsys):
    import subprocess
    root = tmp_path / "ch"
    shutil.copytree(FIX / "claude-plugin", root)
    g = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*g, "init", "-q"], check=True)
    subprocess.run([*g, "add", "-A"], check=True)
    subprocess.run([*g, "commit", "-qm", "init"], check=True)
    subprocess.run([*g, "tag", "-a", "v0.2.0", "-m", "x"], check=True)
    sha = subprocess.run([*g, "rev-parse", "HEAD"], capture_output=True, encoding="utf-8").stdout.strip()
    assert main(["--root", str(root), "--current", "0.2.0", "--dry-run"]) == 0
    assert f'"bootstrap-sha": "{sha}"' in capsys.readouterr().out
