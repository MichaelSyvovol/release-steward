"""PreToolUse guard: blocks hand-made version bumps, released-changelog edits and tags."""
import sys

REASON_TAIL = (
    "Versions, tags and released changelog sections are written by release-please. "
    "Use the release-steward:release skill."
)


def crashed(exc):
    """Deny without imports, exit 0: an exit 2 would make `python3 ... || python ...` re-run and fail open on 127."""
    print('{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", '
          f'"permissionDecisionReason": "Blocked: guard crashed ({type(exc).__name__}). {REASON_TAIL}"}}}}')
    print(f"guard crashed: {exc!r}", file=sys.stderr)
    return 0


# Entry point before the imports, so a failing import (or any load error) still denies.
if __name__ == "__main__":
    try:
        import guard
        code = guard.main()
    except Exception as exc:
        code = crashed(exc)
    sys.exit(code)

import json
import re
import subprocess
from pathlib import Path, PurePosixPath

try:
    import tomllib
except ImportError:  # Python 3.10
    tomllib = None

from detect import ADR_DIRS

JSON_VERSION = re.compile(r'"version"\s*:\s*"([^"]*)"')
TOML_TABLES = ("project", "tool.poetry", "package")
TOML_HEADER = re.compile(r"^\s*\[([^\[\]]+)\]\s*(#.*)?$")
TOML_VERSION = re.compile(r"""^\s*version\s*=\s*["']([^"']*)["']""")
VERSION_FILES = {"plugin.json", "package.json", "pyproject.toml", "Cargo.toml"}
WHOLE_FILE = {".release-please-manifest.json", "version.txt"}
RELEASED = re.compile(r"(?m)^##\s+\[?v?\d+\.\d+\.\d+")
TAG_READ_FLAGS = {"-l", "--list", "-n", "-v", "--verify", "--contains", "--no-contains", "--merged", "--no-merged",
                  "--points-at"}
TAG_VALUE_FLAGS = {"--sort", "--format"}  # formatting only: with a tag name they still create it
YARN_CLASSIC_BUMPS = {"--major", "--minor", "--patch", "--premajor", "--preminor", "--prepatch", "--prerelease"}
ALWAYS_DENIED = {("cargo", "set-version"), ("gh", "release", "create")}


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


def lf(text):
    return text.replace("\r\n", "\n")


def apply_edits(text, edits):
    for e in edits:
        old, new = lf(e.get("old_string", "")), lf(e.get("new_string", ""))
        if old:
            text = text.replace(old, new, -1 if e.get("replace_all") else 1)
    return text


def tracked_paths(root):
    manifest = read(root / ".release-please-manifest.json")
    try:
        pkgs = {"."} | {PurePosixPath(k).as_posix() for k in json.loads(manifest)}
    except (TypeError, ValueError):
        pkgs = {"."}
    names = [*VERSION_FILES, *WHOLE_FILE, "CHANGELOG.md"]
    try:  # extra-files such as plugin/.claude-plugin/plugin.json carry the version too
        cfg = json.loads(read(root / "release-please-config.json")).get("packages", {})
        extra = {(f"{p}/" if p != "." else "") + f["path"] for p, pkg in cfg.items()
                 for f in pkg.get("extra-files", []) if isinstance(f, dict) and isinstance(f.get("path"), str)}
    except (TypeError, ValueError, AttributeError):
        extra = set()
    return {(f"{p}/" if p != "." else "") + n for p in pkgs for n in names} | extra


def toml_versions_regex(text):
    # shortcut: line-based, ignores inline tables and multi-line strings; drop once Python 3.10 support ends
    table, found = None, {}
    for line in text.splitlines():
        if header := TOML_HEADER.match(line):
            table = header.group(1).strip()
        elif table in TOML_TABLES and (m := TOML_VERSION.match(line)):
            found.setdefault(table, m.group(1))
    return tuple(found.get(t) for t in TOML_TABLES)


def toml_versions(text):
    if tomllib is None:
        return toml_versions_regex(text)
    data = tomllib.loads(text)
    out = []
    for table in TOML_TABLES:
        node = data
        for key in table.split("."):
            node = node.get(key) if isinstance(node, dict) else None
        out.append(node.get("version") if isinstance(node, dict) else None)
    return tuple(out)


def json_version(text):
    data = json.loads(text)
    return data.get("version") if isinstance(data, dict) else None


def versions_differ(base, old, new):
    is_json = base.endswith(".json")
    try:
        parse = json_version if is_json else toml_versions
        return parse(old) != parse(new)
    except ValueError:  # JSONDecodeError and TOMLDecodeError
        fallback = JSON_VERSION.findall if is_json else toml_versions_regex
        return fallback(old) != fallback(new)


def check_file(name, tool_input, root, path):
    try:
        rel = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None
    base = PurePosixPath(rel).name
    # plugin.json lives in .claude-plugin/, so match by suffix within the tracked prefixes
    if not any(rel == t or (t.endswith("plugin.json") and rel == t.replace("plugin.json", ".claude-plugin/plugin.json")) for t in tracked_paths(root)):
        return None
    disk = read(path)
    if name == "Write":
        new = lf(tool_input.get("content", ""))
        if disk is None:
            if base in WHOLE_FILE:
                return deny(f"creating {base}")
            if base == "CHANGELOG.md":
                return None
    else:
        if disk is None:
            return None
        new = apply_edits(disk, edits_of(name, tool_input))
    disk = "" if disk is None else lf(disk)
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
    return deny(what) if versions_differ(base, disk, new) else None


def is_local_tag(root, ref):
    try:
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "-q", f"refs/tags/{ref}"],
                           capture_output=True, text=True, encoding="utf-8")
    except OSError:
        return False
    return r.returncode == 0


def check_git_tag(args):
    read, positional = False, False
    it = iter(args)
    for a in it:
        flag = a.split("=", 1)[0]
        if flag in ("-d", "--delete"):
            return deny("deleting a git tag by hand")
        if flag in TAG_READ_FLAGS or re.fullmatch(r"-n\d+", a):
            read = True
        elif a in TAG_VALUE_FLAGS:
            next(it, None)
        elif not a.startswith("-"):
            positional = True
    return deny("creating a git tag by hand") if positional and not read else None


def check_git_push(args, root):
    if any(a in ("--tags", "--follow-tags", "--mirror", "tag") or "refs/tags/" in a for a in args):
        return deny("pushing tags by hand")
    refspecs = [a for a in args if not a.startswith("-")][1:]
    deleting = "-d" in args or "--delete" in args
    # the source names what is pushed; an empty source (":dst") or --delete names a remote ref to delete
    names = (r if deleting else (r.lstrip("+").partition(":")[0] or r.partition(":")[2]) for r in refspecs)
    if any(n and is_local_tag(root, n) for n in names):
        return deny("pushing or deleting tags by hand")
    return None


def check_segment(tokens, root):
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
        if sub == "tag":
            return check_git_tag(args)
        if sub == "push":
            return check_git_push(args, root)
        return None
    if exe in ("poetry", "npm", "pnpm", "yarn") and rest[:1] == ["version"] and any(
            not a.startswith("-") or (exe == "yarn" and a in YARN_CLASSIC_BUMPS) for a in rest[1:]):
        return deny(f"`{exe} version <arg>`")
    for pattern in ALWAYS_DENIED:
        if (exe, *rest[:len(pattern) - 1]) == pattern:
            return deny(f"`{' '.join(pattern)}`")
    return None


def check_shell(command, root):
    # shortcut: regex match on shell text; scripts or aliases can bypass it, the CI audit is the backstop
    for segment in re.split(r"&&|\|\||;|\||\r?\n", command):
        if result := check_segment(segment.split(), root):
            return result
    return None


def decide(event, cwd):
    cwd = Path(cwd).resolve()
    name, tool_input = event.get("tool_name"), event.get("tool_input") or {}
    if name in ("Bash", "PowerShell"):
        root = repo_root(cwd)
        return check_shell(tool_input.get("command", ""), root) if root and adopted(root) else None
    if name in ("Write", "Edit", "MultiEdit"):
        path = (cwd / tool_input.get("file_path", "")).resolve()
        root = repo_root(path.parent)
        return check_file(name, tool_input, root, path) if root and adopted(root) else None
    return None


def main():
    try:
        event = json.loads(sys.stdin.read())
        result = decide(event, Path(event.get("cwd") or "."))
    except Exception as exc:  # fail closed: a crashing guard must not let a bump through
        return crashed(exc)
    if result:
        print(json.dumps(result))
    return 0

