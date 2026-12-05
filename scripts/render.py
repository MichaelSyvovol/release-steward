"""Render release-please config and manifest from a recommend() result."""
import argparse
import json
import sys
from pathlib import Path

PLUGIN_FILE = {"type": "json", "path": ".claude-plugin/plugin.json", "jsonpath": "$.version"}


def _tag_options(tag_format, name):
    # shortcut: option names are UNVERIFIED until Task 13 runs on GitHub; fix them only here.
    if tag_format == "{name}--v{version}":
        return {"include-component-in-tag": True, "component": name, "tag-separator": "--"}
    if tag_format == "{name}-v{version}":
        return {"include-component-in-tag": True, "component": name}
    return {"include-component-in-tag": False}


def config(rec, name):
    if rec["tag_format"] == "per-package":
        packages = {p["path"]: {
            "release-type": p["release_type"], "package-name": p["name"],
            "extra-files": [PLUGIN_FILE] if p["tag_format"] == "{name}--v{version}" else [],
            **_tag_options(p["tag_format"], p["name"])} for p in rec["packages"]}
        return {"bump-minor-pre-major": True, "packages": packages}
    return {"release-type": rec["release_type"], "bump-minor-pre-major": True,
            "packages": {".": {"package-name": name, "extra-files": rec["extra_files"],
                               **_tag_options(rec["tag_format"], name)}}}


def manifest(rec, current=None):
    if rec["tag_format"] == "per-package":
        return {p["path"]: current or "0.1.0" for p in rec["packages"]}
    version = current or rec["start_version"]
    if version is None:
        raise ValueError("start_version is None: pass the existing version as current")
    return {".": version}


def write(rec, name, out, current=None):
    out = Path(out)
    files = {out / "release-please-config.json": config(rec, name),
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
    rec = recommend(detect(args.root))
    name = args.name or Path(args.root).resolve().name
    if args.dry_run:
        print(json.dumps(config(rec, name), indent=2))
        print(json.dumps(manifest(rec, args.current), indent=2))
        return 0
    for p in write(rec, name, args.out or args.root, args.current):
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
