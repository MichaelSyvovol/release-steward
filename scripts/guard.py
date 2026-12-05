"""PreToolUse guard: blocks hand-made version bumps, released-changelog edits and tags."""
import json
import re
import sys
from pathlib import Path

from detect import ADR_DIRS

REASON_TAIL = (
    "Versions, tags and released changelog sections are written by release-please. "
    "Use the release-steward:release skill."
)
JSON_VERSION = re.compile(r'"version"\s*:\s*"[^"]*"')
TOML_VERSION = re.compile(r"(?m)^version\s*=\s*[\"'][^\"']*[\"']")
VERSION_RE = {
    "plugin.json": JSON_VERSION,
    "package.json": JSON_VERSION,
    "pyproject.toml": TOML_VERSION,
    "Cargo.toml": TOML_VERSION,
}
WHOLE_FILE = {".release-please-manifest.json", "version.txt"}
TAG_LIKE = re.compile(r"(^|[-/:])v\d+\.\d+")
RELEASED = re.compile(r"(?m)^## \[?\d")
TAG_READ_FLAGS = {"-l", "--list", "--contains", "-v", "--verify", "-n", "--points-at", "--merged", "--no-merged"}
ALWAYS_DENIED = {
    ("npm", "version"), ("pnpm", "version"), ("yarn", "version"),
    ("cargo", "set-version"), ("gh", "release", "create"),
}


def deny(what):
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": f"Blocked: {what}. {REASON_TAIL}",
    }}


def repo_root(cwd):
    for d in [cwd, *cwd.parents]:
        if (d / ".git").exists():
            return d
    return None


def adopted(root):
    return (root / "release-please-config.json").is_file() and any(
        any((root / d).glob("*versioning-scheme*.md")) for d in ADR_DIRS)


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def edits_of(name, tool_input):
    if name == "MultiEdit":
        return tool_input.get("edits", [])
    return [tool_input]


def apply_edits(text, edits):
    for e in edits:
        old, new = e.get("old_string", ""), e.get("new_string", "")
        if old:
            text = text.replace(old, new, -1 if e.get("replace_all") else 1)
    return text


def tracked_paths(root):
    manifest = read(root / ".release-please-manifest.json")
    try:
        pkgs = {"."} | set(json.loads(manifest))
    except (TypeError, ValueError):
        pkgs = {"."}
    names = [*VERSION_RE, *WHOLE_FILE, "CHANGELOG.md"]
    return {(f"{p}/" if p != "." else "") + n for p in pkgs for n in names}


def check_file(name, tool_input, root, cwd):
    path = Path(tool_input.get("file_path", ""))
    path = path if path.is_absolute() else cwd / path
    try:
        rel = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None
    base = path.name
    # plugin.json lives in .claude-plugin/, so match by suffix within the tracked prefixes
    if not any(rel == t or (t.endswith("plugin.json") and rel == t.replace("plugin.json", ".claude-plugin/plugin.json")) for t in tracked_paths(root)):
        return None
    disk = read(path)
    if name == "Write":
        new = tool_input.get("content", "")
        if disk is None:
            return deny(f"creating {base}") if base in WHOLE_FILE else None
    else:
        if disk is None:
            return None
        new = apply_edits(disk, edits_of(name, tool_input))
    if base == "CHANGELOG.md":
        m = RELEASED.search(disk)
        if not m:
            return None
        n = RELEASED.search(new)
        if not n or new[n.start():] != disk[m.start():]:
            return deny("a change to a released section of CHANGELOG.md")
        return None
    what = f"a hand-made version change in {base}"
    if base in WHOLE_FILE:
        return deny(what) if disk != new else None
    version_re = VERSION_RE[base]
    return deny(what) if version_re.findall(disk) != version_re.findall(new) else None


def check_segment(tokens):
    tokens = [t.strip("\"'") for t in tokens]
    while tokens and "=" in tokens[0] and not tokens[0].startswith("-"):
        tokens = tokens[1:]
    if not tokens:
        return None
    exe = re.sub(r"\.(exe|cmd)$", "", tokens[0].replace("\\", "/").rsplit("/", 1)[-1], flags=re.I)
    rest = tokens[1:]
    if exe in ("bump2version", "bumpversion"):
        return deny(f"`{exe}`")
    if exe == "git":
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if rest[0] in ("-c", "-C") else rest[1:]
        sub, args = (rest[0], rest[1:]) if rest else ("", [])
        if sub == "tag" and not TAG_READ_FLAGS & set(args) and any(not a.startswith("-") for a in args):
            return deny("creating a git tag by hand")
        if sub == "push" and any(
            a in ("--tags", "--follow-tags", "--mirror", "tag") or "refs/tags/" in a
            or (not a.startswith("-") and TAG_LIKE.search(a))
            for a in args
        ):
            return deny("pushing tags by hand")
        return None
    if exe == "poetry" and rest[:1] == ["version"] and any(not a.startswith("-") for a in rest[1:]):
        return deny("`poetry version <arg>`")
    for pattern in ALWAYS_DENIED:
        if (exe, *rest[:len(pattern) - 1]) == pattern:
            return deny(f"`{' '.join(pattern)}`")
    return None


def check_shell(command):
    # shortcut: regex match on shell text; scripts or aliases can bypass it, the CI audit is the backstop
    for segment in re.split(r"&&|\|\||;|\||\r?\n", command):
        if result := check_segment(segment.split()):
            return result
    return None


def decide(event, cwd):
    root = repo_root(Path(cwd))
    if root is None or not adopted(root):
        return None
    name, tool_input = event.get("tool_name"), event.get("tool_input") or {}
    if name in ("Bash", "PowerShell"):
        return check_shell(tool_input.get("command", ""))
    if name in ("Write", "Edit", "MultiEdit"):
        return check_file(name, tool_input, root, Path(cwd))
    return None


def main():
    try:
        event = json.loads(sys.stdin.read())
        result = decide(event, Path(event.get("cwd") or "."))
    except Exception as exc:  # fail closed: a crashing guard must not let a bump through
        print(json.dumps(deny(f"guard crashed ({type(exc).__name__})")))
        print(f"guard crashed: {exc!r}", file=sys.stderr)
        return 2
    if result:
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
