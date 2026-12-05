import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_manifests_are_valid():
    plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    assert plugin["name"] == "release-steward"
    assert plugin["version"] == "0.1.0"
    assert market["name"] == "release-steward-local"
    assert market["plugins"][0]["source"] == "./"
