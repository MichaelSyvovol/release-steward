"""Recommend a versioning scheme from detect() facts by applying references/decision-matrix.md."""
import argparse
import json
import re
import sys
from pathlib import Path

PLUGIN = ".claude-plugin/plugin.json"
GAMES = ("unity", "android-gradle", "xcode")
NATIVE = {"package-json": "node", "pyproject": "python", "cargo": "rust", "go-mod": "go"}


def _plugin_path(facts):
    """plugin.json path; a plugin in a subfolder named by the root marketplace (plugin_dir) counts as root."""
    d = facts.get("plugin_dir")
    return PLUGIN if d in (None, ".") else f"{d}/{PLUGIN}"


def _root(facts, *kinds):
    """First root-level manifest of one of the kinds (plugin.json counts as root)."""
    return next((m for m in facts["manifests"] if m["kind"] in kinds
                 and (m["path"] in (PLUGIN, _plugin_path(facts)) or "/" not in m["path"])), None)


def _native(facts):
    m = _root(facts, *NATIVE)
    return NATIVE[m["kind"]] if m else "simple"


def _game(facts):
    return any(m["kind"] in GAMES for m in facts["manifests"])


def _private(facts):
    m = _root(facts, "package-json")
    return bool(m and m["private"])


# (product type, matches, scheme, tag format, release type, detector, reason); first match wins
ROWS = [
    ("Claude Code plugin", lambda f: _root(f, "claude-plugin"), "semver", "{name}--v{version}",
     lambda f: "simple", "plugin-surface",
     "plugin versions follow SemVer and dependencies resolve tags named {plugin-name}--v{version}"),
    ("Monorepo", lambda f: f["workspaces"], "semver", "per-package", lambda f: None, None,
     "each package has its own consumers and breaking changes; one shared version bumps unchanged packages"),
    ("Live-service game", lambda f: f.get("live_service") is True and _game(f), "marketing+build",
     "v{version}", lambda f: "simple", None,
     "SemVer's API meaning does not apply to players; the protocol and save data get their own versions"),
    ("Unity or mobile game", _game, "marketing+build", "v{version}", lambda f: "simple", None,
     "player-facing X.Y.Z plus a store build number that CI increments on every upload"),
    ("Web API", lambda f: {"openapi", "protobuf"} & set(f["surfaces"]), "semver", "v{version}", _native, None,
     "clients break on contract changes, so the contract's major version goes in the path"),
    ("Private npm package or web app", lambda f: _private(f), "semver", "v{version}",
     lambda f: "node", None, "nobody depends on it by code; SemVer signals change size and keeps releases traceable"),
    ("npm library", lambda f: _root(f, "package-json"), "semver", "v{version}", lambda f: "node", None,
     "consumers install by caret range, so an unmarked break reaches them automatically"),
    ("Python library", lambda f: _root(f, "pyproject"), "semver", "v{version}", lambda f: "python", "griffe",
     "a PR title alone is not evidence of a breaking change; griffe can compare the public API once approved"),
    ("Rust crate", lambda f: _root(f, "cargo"), "semver", "v{version}", lambda f: "rust", None,
     "Cargo resolves dependencies by SemVer and treats a 0.x minor bump as breaking"),
    ("Go module", lambda f: _root(f, "go-mod"), "semver", "v{version}", lambda f: "go", None,
     "Go reads module versions only from vX.Y.Z tags"),
    ("Anything else", lambda f: True, "semver", "v{version}", lambda f: "simple", None,
     "SemVer 2.0.0 is the general default; with no detector the audit reports UNVERIFIED"),
]


def _packages(facts):
    """One entry per workspace package, from manifests located in subfolders."""
    dirs = {}
    for m in facts["manifests"]:
        if m["kind"] == "marketplace":
            continue
        d = m["path"][:-len("/" + PLUGIN)] if m["path"].endswith("/" + PLUGIN) else m["path"].rpartition("/")[0]
        if d:
            dirs.setdefault(d, []).append(m)
    out = []
    for d, ms in sorted(dirs.items()):
        sub = {"manifests": [{**m, "path": m["path"][len(d) + 1:]} for m in ms],
               "workspaces": False, "surfaces": []}
        row = next(r for r in ROWS if r[1](sub))
        plugin = row[0] == "Claude Code plugin"
        out.append({"path": d, "name": ms[0]["name"] or Path(d).name,
                    "tag_format": "{name}--v{version}" if plugin else "{name}-v{version}",
                    "release_type": row[4](sub)})
    return out


def recommend(facts):
    product, _, scheme, tag_format, release_type, detector, reason = next(r for r in ROWS if r[1](facts))
    released = any(re.search(r"\d+\.\d+\.\d+", t) for t in facts["tags"]) \
        or any(m["version"] for m in facts["manifests"])
    out = {
        "product_type": product, "scheme": scheme, "tag_format": tag_format,
        "release_type": release_type(facts), "detector": detector,
        "start_version": None if released else "0.1.0",
        "extra_files": [{"type": "json", "path": _plugin_path(facts), "jsonpath": "$.version"}]
        if product == "Claude Code plugin" else [],
        "reasons": [f"{product}: {reason}"],
    }
    if product == "Monorepo":
        out["packages"] = _packages(facts)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--facts")
    args = ap.parse_args(argv)
    if args.facts:
        facts = json.loads(Path(args.facts).read_text(encoding="utf-8-sig"))
    else:
        from detect import detect
        facts = detect(args.root)
    print(json.dumps(recommend(facts), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
