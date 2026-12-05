"""PreToolUse guard: blocks hand-made version bumps, released-changelog edits and tags."""
import json
import re
import sys
from pathlib import Path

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
    adr = root / "docs" / "adr"
    return (root / "release-please-config.json").is_file() and adr.is_dir() and any(adr.glob("*versioning-scheme*.md"))


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def edits_of(name, tool_input):
    if name == "MultiEdit":
        return [(e.get("old_string", ""), e.get("new_string", "")) for e in tool_input.get("edits", [])]
    return [(tool_input.get("old_string", ""), tool_input.get("new_string", ""))]


def check_file(name, tool_input, root, cwd):
    path = Path(tool_input.get("file_path", ""))
    path = path if path.is_absolute() else cwd / path
    base = path.name
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return None
    disk = read(path)
    if base == "CHANGELOG.md":
        if disk is None or not (m := RELEASED.search(disk)):
            return None
        if name == "Write":
            new = tool_input.get("content", "")
            n = RELEASED.search(new)
            if not n or new[n.start():] != disk[m.start():]:
                return deny("a Write that changes released sections of CHANGELOG.md")
        elif any(o and disk.rfind(o) >= m.start() for o, _ in edits_of(name, tool_input)):
            return deny("an edit inside a released section of CHANGELOG.md")
        return None
    version_re = VERSION_RE.get(base)
    if base not in WHOLE_FILE and version_re is None:
        return None
    what = f"a hand-made version change in {base}"
    if name == "Write":
        new = tool_input.get("content", "")
        if disk is None:
            return deny(what) if base in WHOLE_FILE else None
        old = disk
    else:
        pairs = edits_of(name, tool_input)
        if base in WHOLE_FILE:
            return deny(what) if any(o != n for o, n in pairs) else None
        return deny(what) if any(version_re.findall(o) != version_re.findall(n) for o, n in pairs) else None
    if base in WHOLE_FILE:
        return deny(what) if old != new else None
    return deny(what) if version_re.findall(old) != version_re.findall(new) else None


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
        if "-C" in rest:
            rest = rest[rest.index("-C") + 2:]
        sub, args = (rest[0], rest[1:]) if rest else ("", [])
        if sub == "tag" and not TAG_READ_FLAGS & set(args) and any(not a.startswith("-") for a in args):
            return deny("creating a git tag by hand")
        if sub == "push" and any(a in ("--tags", "--follow-tags") or "refs/tags/" in a for a in args):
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
        return 2
    if result:
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
