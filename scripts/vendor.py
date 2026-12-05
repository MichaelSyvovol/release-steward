"""Copy the audit scripts into a target repo's .release-steward/ (the plugin is private, CI cannot fetch it)."""
import argparse
import json
import shutil
import sys
from pathlib import Path

FILES = ("audit.py", "surface.py", "versions.py")


def plugin_version(plugin_root):
    """Label for the vendored copy: the plugin's own version, never one typed by an agent."""
    data = json.loads((Path(plugin_root) / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8-sig"))
    return data.get("version") or "unversioned"


def vendor(target, plugin_root, version, dry_run=False):
    dest = Path(target) / ".release-steward"
    paths = [dest / f for f in (*FILES, "VERSION")]
    if dry_run:
        return paths
    dest.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        shutil.copyfile(Path(plugin_root) / "scripts" / f, dest / f)
    (dest / "VERSION").write_text(version + "\n", encoding="utf-8")
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--version", help="default: this plugin's plugin.json version, else 'unversioned'")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    plugin_root = Path(__file__).resolve().parent.parent
    for p in vendor(args.target, plugin_root, args.version or plugin_version(plugin_root), args.dry_run):
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
