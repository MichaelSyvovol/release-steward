import json
import subprocess
from pathlib import Path

import surface

PLUGIN = '{"name": "demo"}'.replace("\n", "\r\n")
HOOKS = json.dumps({"hooks": {
    "PreToolUse": [{"matcher": "Bash", "hooks": []}],
    "SessionStart": [{"hooks": []}],
}})
FILES = {
    ".claude-plugin/plugin.json": PLUGIN,
    "hooks/hooks.json": HOOKS,
    "skills/assess/SKILL.md": "",
    "agents/x.md": "",
    "commands/go.md": "",
    "README.md": "",
}


def test_extract():
    assert surface.extract(FILES) == {
        "plugin": ["demo"],
        "skills": ["assess"],
        "agents": ["x"],
        "commands": ["go"],
        "hooks": ["PreToolUse:Bash", "SessionStart:"],
    }


def test_extract_crlf_plugin_json():
    files = {".claude-plugin/plugin.json": '{\r\n  "name": "demo"\r\n}\r\n'}
    assert surface.extract(files)["plugin"] == ["demo"]


def test_diff():
    base = surface.extract(FILES)
    removed = surface.extract({k: v for k, v in FILES.items() if "assess" not in k})
    assert surface.diff(base, removed) == "major"
    assert surface.diff(removed, base) == "minor"
    assert surface.diff(base, base) == "none"
    renamed = surface.extract({**{k: v for k, v in FILES.items() if "assess" not in k},
                               "skills/other/SKILL.md": ""})
    assert surface.diff(base, renamed) == "major"


def test_at_ref_equals_at_path(tmp_path: Path):
    for rel, text in FILES.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))

    def git(*a):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t",
                        "-c", "user.email=t@t", *a], check=True,
                       capture_output=True, encoding="utf-8")

    git("init")
    git("add", ".")
    git("commit", "-m", "init")
    git("tag", "v0.1.0")
    assert surface.at_ref(tmp_path, "v0.1.0") == surface.at_path(tmp_path)
    assert surface.at_path(tmp_path)["skills"] == ["assess"]
