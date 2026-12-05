import json
from pathlib import Path

import pytest

from detect import detect
from recommend import recommend

FIX = Path(__file__).resolve().parent / "fixtures"
EXPECTED = json.loads((FIX / "expected.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_fixture_recommendations(name):
    got = recommend(detect(FIX / name))
    for key, value in EXPECTED[name].items():
        assert got[key] == value, key
    assert got["reasons"]


def facts(*manifests, **extra):
    ms = [{"path": p, "kind": k, "version": None, "name": "n", "private": False, **o}
          for p, k, o in manifests]
    return {"manifests": ms, "workspaces": False, "tags": [], "surfaces": [], **extra}


@pytest.mark.parametrize("f, product, scheme, release_type", [
    (facts(("ProjectSettings/ProjectSettings.asset", "unity", {}), live_service=True),
     "Live-service game", "marketing+build", "simple"),
    (facts(("package.json", "package-json", {}), surfaces=["openapi"]), "Web API", "semver", "node"),
    (facts(("package.json", "package-json", {})), "npm library", "semver", "node"),
    (facts(("Cargo.toml", "cargo", {})), "Rust crate", "semver", "rust"),
    (facts(("go.mod", "go-mod", {})), "Go module", "semver", "go"),
    (facts(), "Anything else", "semver", "simple"),
])
def test_other_rows(f, product, scheme, release_type):
    r = recommend(f)
    assert (r["product_type"], r["scheme"], r["release_type"]) == (product, scheme, release_type)


def test_start_version_none_with_tags_or_version():
    assert recommend(facts(tags=["v1.2.3"]))["start_version"] is None
    assert recommend(facts(("go.mod", "go-mod", {"version": "1.0.0"})))["start_version"] is None
    assert recommend(facts(tags=["foo"]))["start_version"] == "0.1.0"


def test_plugin_extra_files():
    r = recommend(facts((".claude-plugin/plugin.json", "claude-plugin", {})))
    assert r["extra_files"] == [{"type": "json", "path": ".claude-plugin/plugin.json", "jsonpath": "$.version"}]


def test_row_order():
    unity = ("ProjectSettings/ProjectSettings.asset", "unity", {})
    assert recommend(facts(unity, ("package.json", "package-json", {})))["product_type"] == "Unity or mobile game"
    plugin = (".claude-plugin/plugin.json", "claude-plugin", {})
    assert recommend(facts(plugin, ("pyproject.toml", "pyproject", {})))["product_type"] == "Claude Code plugin"
    assert recommend(facts(("package.json", "package-json", {"private": True})))["product_type"] \
        == "Private npm package or web app"
    assert recommend(facts(("package.json", "package-json", {"private": False})))["product_type"] == "npm library"
