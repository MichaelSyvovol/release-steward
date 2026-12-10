"""Gather versioning facts about a project tree (read-only, stdlib only)."""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

# Vendored, generated or build trees: their manifests belong to dependencies, not the project.
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "Library", "Temp", "Pods", "vendor", "build",
             "target", "dist", "__pycache__", "__fixtures__", "testdata"}
TEST_DIRS = {"tests", "test", "spec"}
CI_FILES = {".gitlab-ci.yml", "azure-pipelines.yml", "Jenkinsfile", "bitbucket-pipelines.yml"}
ADR_DIRS = ("docs/adr", "docs/decisions", "adr")


def _read(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")


def _json(path):
    if not path.is_file():
        return {}
    try:
        data = json.loads(_read(path))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _str(v):
    return v if isinstance(v, str) else None


def _toml(path, table):
    """(name, version) of one top-level TOML table."""
    text = _read(path)
    try:
        import tomllib
    except ImportError:
        # shortcut: double-quoted name/version keys of one table only; drop on 3.11+ only
        m = re.search(rf"^\[{re.escape(table)}\]\s*$((?:(?!^\[).)*)", text, re.MULTILINE | re.DOTALL)
        body = m[1] if m else ""
        get = lambda key: (re.search(rf'^{key}\s*=\s*"([^"]+)"', body, re.MULTILINE) or [None, None])[1]
        return get("name"), get("version")
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None, None
    t = doc.get(table, {})
    return _str(t.get("name")), _str(t.get("version"))


def _match(pattern, text):
    m = re.search(pattern, text, re.MULTILINE)
    return m[1].strip() if m else None


def _manifest(path, rel):
    """Manifest dict for a version-bearing file or project folder, or None."""
    name, parent = path.name, path.parent.name
    entry = lambda kind, n=None, v=None, private=None: {
        "path": rel, "kind": kind, "version": v, "name": n, "private": private}
    if parent == ".claude-plugin" and name in ("plugin.json", "marketplace.json"):
        d = _json(path)
        kind = "claude-plugin" if name == "plugin.json" else "marketplace"
        return entry(kind, _str(d.get("name")), _str(d.get("version")))
    if name == "package.json":
        d = _json(path)
        return entry("package-json", _str(d.get("name")), _str(d.get("version")),
                     d.get("private") is True)
    if name == "pyproject.toml":
        return entry("pyproject", *_toml(path, "project"))
    if name == "Cargo.toml":
        return entry("cargo", *_toml(path, "package"))
    if name == "go.mod":
        return entry("go-mod", _match(r"^module\s+(\S+)", _read(path)))
    if name == "ProjectSettings.asset" and parent == "ProjectSettings":
        text = _read(path)
        return entry("unity", _match(r"^\s*productName:\s*(.+)$", text),
                     _match(r"^\s*bundleVersion:\s*(.+)$", text))
    if name in ("build.gradle", "build.gradle.kts"):
        text = _read(path)
        version = _match(r"""versionName\s*=?\s*["']([^"']+)""", text)
        if version or "com.android.application" in text:
            return entry("android-gradle", _match(r"""applicationId\s*=?\s*["']([^"']+)""", text),
                         version)
    if path.suffix == ".xcodeproj":
        pbx = path / "project.pbxproj"
        version = _match(r"MARKETING_VERSION\s*=\s*\"?([^\";]+)", _read(pbx)) if pbx.is_file() else None
        return entry("xcode", path.stem, version)
    return None


def _tags(root):
    try:
        r = subprocess.run(["git", "-C", str(root), "tag"], capture_output=True, encoding="utf-8")
    except OSError:
        return []
    return r.stdout.split() if r.returncode == 0 else []


def _workspaces(root):
    """Only explicit declarations count: embedded packages (UPM, CocoaPods) are not a monorepo."""
    cargo = root / "Cargo.toml"
    return ("workspaces" in _json(root / "package.json")
            or (root / "pnpm-workspace.yaml").is_file()
            or (root / "go.work").is_file()
            or (cargo.is_file() and bool(re.search(r"^\[workspace[.\]]", _read(cargo), re.MULTILINE)))
            or len(_json(root / ".release-please-manifest.json")) > 1)


def _plugin_dir(root):
    """Folder holding .claude-plugin/plugin.json: "." at the root, else the root marketplace's one local source."""
    if (root / ".claude-plugin" / "plugin.json").is_file():
        return "."
    plugins = _json(root / ".claude-plugin" / "marketplace.json").get("plugins")
    if not isinstance(plugins, list) or len(plugins) != 1 or not isinstance(plugins[0], dict):
        return None
    source = plugins[0].get("source")
    if not isinstance(source, str) or not source.startswith("./"):
        return None
    d = source[2:].strip("/")
    return d if d and ".." not in d.split("/") and (root / d / ".claude-plugin" / "plugin.json").is_file() else None


def detect(root):
    root = Path(root)
    manifests, ci, surfaces = [], [], set()
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        rel_dir = here.relative_to(root).as_posix()
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS
                             and not (d == "fixtures" and here.name in TEST_DIRS))
        if here.name in ("migrations", "alembic"):
            surfaces.add("db-migrations")
        for name in [d for d in dirnames if d.endswith(".xcodeproj")] + sorted(filenames):
            path = here / name
            rel = path.relative_to(root).as_posix()
            if name.endswith(".xcodeproj"):
                dirnames.remove(name)
            found = _manifest(path, rel)
            if found:
                manifests.append(found)
            if name in CI_FILES or (rel_dir == ".github/workflows" and name.endswith((".yml", ".yaml"))) \
                    or rel == ".circleci/config.yml":
                ci.append(rel)
            if name.endswith(".proto"):
                surfaces.add("protobuf")
            if re.fullmatch(r"(openapi|swagger)\.(ya?ml|json)", name, re.IGNORECASE):
                surfaces.add("openapi")
            if name == "alembic.ini":
                surfaces.add("db-migrations")
    return {
        "has_git": (root / ".git").exists(),
        "manifests": manifests,
        "workspaces": _workspaces(root),
        "tags": _tags(root) if (root / ".git").exists() else [],
        "ci": ci,
        "surfaces": sorted(surfaces),
        "adr_dir": next((d for d in ADR_DIRS if (root / d).is_dir()), None),
        "plugin_dir": _plugin_dir(root),
    }


def references_stale(plugin_root, today):
    """references/*.md with no `verified:` date or one more than 365 days before today."""
    out = []
    for path in sorted(Path(plugin_root, "references").glob("*.md")):
        m = re.search(r"^verified:\s*(\d{4}-\d{2}-\d{2})", _read(path), re.MULTILINE)
        if not m or (today - date.fromisoformat(m[1])).days > 365:
            out.append(f"references/{path.name}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--stale-references", action="store_true",
                    help="list this plugin's references/*.md verified more than 12 months ago")
    args = ap.parse_args(argv)
    if args.stale_references:
        print(json.dumps(references_stale(Path(__file__).resolve().parent.parent, date.today())))
        return 0
    print(json.dumps(detect(args.root), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
