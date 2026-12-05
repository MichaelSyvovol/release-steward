"""Gather versioning facts about a project tree (read-only, stdlib only)."""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

# Vendored or generated trees: Unity's Library/PackageCache alone holds hundreds of package.json files.
SKIP_DIRS = {".git", "node_modules", ".venv", "Library"}
CI_FILES = {".gitlab-ci.yml", "azure-pipelines.yml", "Jenkinsfile", "bitbucket-pipelines.yml"}
ADR_DIRS = ("docs/adr", "docs/decisions", "adr")


def _read(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")


def _json(path):
    try:
        data = json.loads(_read(path))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _str(v):
    return v if isinstance(v, str) else None


def _toml(path, table):
    """(name, version, whole document or None) for one top-level TOML table."""
    text = _read(path)
    try:
        import tomllib
    except ImportError:
        # shortcut: double-quoted name/version keys of one table only; drop on 3.11+ only
        m = re.search(rf"^\[{re.escape(table)}\]\s*$((?:(?!^\[).)*)", text, re.MULTILINE | re.DOTALL)
        body = m[1] if m else ""
        get = lambda key: (re.search(rf'^{key}\s*=\s*"([^"]+)"', body, re.MULTILINE) or [None, None])[1]
        return get("name"), get("version"), None
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None, None, {}
    t = doc.get(table, {})
    return _str(t.get("name")), _str(t.get("version")), doc


def _match(pattern, text):
    m = re.search(pattern, text, re.MULTILINE)
    return m[1].strip() if m else None


def _manifest(path, rel):
    """(manifest dict, package dir, declares a workspace) or None."""
    name, parent = path.name, path.parent.name
    entry = lambda kind, n=None, v=None, private=None: {
        "path": rel, "kind": kind, "version": v, "name": n, "private": private}
    pkg = Path(rel).parent
    if parent == ".claude-plugin" and name in ("plugin.json", "marketplace.json"):
        d = _json(path)
        kind = "claude-plugin" if name == "plugin.json" else "marketplace"
        return entry(kind, _str(d.get("name")), _str(d.get("version"))), pkg.parent, False
    if name == "package.json":
        d = _json(path)
        return (entry("package-json", _str(d.get("name")), _str(d.get("version")),
                      d.get("private") is True), pkg, "workspaces" in d)
    if name == "pyproject.toml":
        n, v, _ = _toml(path, "project")
        return entry("pyproject", n, v), pkg, False
    if name == "Cargo.toml":
        n, v, doc = _toml(path, "package")
        ws = "workspace" in doc if doc is not None else bool(re.search(r"^\[workspace\]", _read(path), re.MULTILINE))
        return entry("cargo", n, v), pkg, ws
    if name == "go.mod":
        return entry("go-mod", _match(r"^module\s+(\S+)", _read(path))), pkg, False
    if name == "ProjectSettings.asset" and parent == "ProjectSettings":
        text = _read(path)
        return (entry("unity", _match(r"^\s*productName:\s*(.+)$", text),
                      _match(r"^\s*bundleVersion:\s*(.+)$", text)), pkg.parent, False)
    if name in ("build.gradle", "build.gradle.kts"):
        text = _read(path)
        version = _match(r"""versionName\s*=?\s*["']([^"']+)""", text)
        if version or "com.android.application" in text:
            return (entry("android-gradle", _match(r"""applicationId\s*=?\s*["']([^"']+)""", text),
                          version), pkg, False)
    if path.suffix == ".xcodeproj":
        pbx = path / "project.pbxproj"
        version = _match(r"MARKETING_VERSION\s*=\s*\"?([^\";]+)", _read(pbx)) if pbx.is_file() else None
        return entry("xcode", path.stem, version), pkg, False
    return None


def _tags(root):
    try:
        r = subprocess.run(["git", "-C", str(root), "tag"], capture_output=True, encoding="utf-8")
    except OSError:
        return []
    return r.stdout.split() if r.returncode == 0 else []


def detect(root):
    root = Path(root)
    manifests, packages, ci, surfaces = [], set(), [], set()
    workspaces = False
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        rel_dir = here.relative_to(root).as_posix()
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        if here.name in ("migrations", "alembic"):
            surfaces.add("db-migrations")
        for name in [d for d in dirnames if d.endswith(".xcodeproj")] + sorted(filenames):
            path = here / name
            rel = path.relative_to(root).as_posix()
            if name.endswith(".xcodeproj"):
                dirnames.remove(name)
            found = _manifest(path, rel)
            if found:
                manifests.append(found[0])
                packages.add(found[1].as_posix())
                workspaces = workspaces or found[2]
            if name == "pnpm-workspace.yaml":
                workspaces = True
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
        "workspaces": workspaces or len(packages - {"."}) > 1,
        "tags": _tags(root) if (root / ".git").exists() else [],
        "ci": ci,
        "surfaces": sorted(surfaces),
        "adr_dir": next((d for d in ADR_DIRS if (root / d).is_dir()), None),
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
    print(json.dumps(detect(ap.parse_args(argv).root), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
