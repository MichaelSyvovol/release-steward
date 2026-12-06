"""Render release-please config and manifest from a recommend() result."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

PLUGIN_FILE = {"type": "json", "path": ".claude-plugin/plugin.json", "jsonpath": "$.version"}
TAG_FORMATS = ("{name}--v{version}", "{name}-v{version}", "v{version}")


def _tag_options(tag_format, name):
    # shortcut: option names (and "bootstrap-sha" in config()) are UNVERIFIED until a real release-please
    # run on GitHub; fix them only here.
    if tag_format == "{name}--v{version}":
        return {"include-component-in-tag": True, "component": name, "tag-separator": "--"}
    if tag_format == "{name}-v{version}":
        return {"include-component-in-tag": True, "component": name}
    return {"include-component-in-tag": False}


def _release_as(name, version, tags):
    """Pin the first release to the manifest version until a tag in any of our formats carries it."""
    own = {f"{prefix}{version}" for prefix in (f"{name}--v", f"{name}-v", "v")}
    return {} if version is None or own & set(tags) else {"release-as": version}


def _tag(tag_format, name, version):
    return tag_format.replace("{name}", name).replace("{version}", version)


def old_format_tag(rec, name, version, tags):
    """The tag carrying this version in another format, when the package's own format has no such tag."""
    if version is None or rec["tag_format"] == "per-package" or _tag(rec["tag_format"], name, version) in tags:
        return None
    return next((t for t in (_tag(f, name, version) for f in TAG_FORMATS) if t in tags), None)


def config(rec, name, current=None, tags=(), bootstrap_sha=None):
    if rec["tag_format"] == "per-package":
        packages = {p["path"]: {
            "release-type": p["release_type"], "package-name": p["name"],
            "extra-files": [PLUGIN_FILE] if p["tag_format"] == "{name}--v{version}" else [],
            **_tag_options(p["tag_format"], p["name"]),
            **_release_as(p["name"], current or "0.1.0", tags)}
            for p in rec["packages"]}
        return {"bump-minor-pre-major": True, "packages": packages}
    version = current or rec["start_version"]
    bootstrap = {"bootstrap-sha": bootstrap_sha} if bootstrap_sha and old_format_tag(rec, name, version, tags) else {}
    return {"release-type": rec["release_type"], "bump-minor-pre-major": True, **bootstrap,
            "packages": {".": {"package-name": name, "extra-files": rec["extra_files"],
                               **_tag_options(rec["tag_format"], name),
                               **_release_as(name, version, tags)}}}


def manifest(rec, current=None):
    if rec["tag_format"] == "per-package":
        return {p["path"]: current or "0.1.0" for p in rec["packages"]}
    version = current or rec["start_version"]
    if version is None:
        raise ValueError("start_version is None: pass the existing version as current")
    return {".": version}


def write(rec, name, out, current=None, tags=(), bootstrap_sha=None):
    out = Path(out)
    files = {out / "release-please-config.json": config(rec, name, current, tags, bootstrap_sha),
             out / ".release-please-manifest.json": manifest(rec, current)}
    for path, data in files.items():
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return list(files)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--name")
    ap.add_argument("--out")
    ap.add_argument("--current", help="existing version; required when the project already has releases")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    from detect import detect
    from recommend import recommend
    facts = detect(args.root)
    rec = recommend(facts)
    name = args.name or Path(args.root).resolve().name
    sha = None
    if old := old_format_tag(rec, name, args.current or rec["start_version"], facts["tags"]):
        sha = subprocess.run(["git", "-C", args.root, "rev-list", "-n", "1", old], check=True,
                             capture_output=True, encoding="utf-8").stdout.strip()
    if args.dry_run:
        print(json.dumps(config(rec, name, args.current, facts["tags"], sha), indent=2))
        print(json.dumps(manifest(rec, args.current), indent=2))
        return 0
    for p in write(rec, name, args.out or args.root, args.current, facts["tags"], sha):
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
