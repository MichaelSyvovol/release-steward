import re
import subprocess
import sys
from pathlib import Path

from vendor import plugin_version, vendor

ROOT = Path(__file__).resolve().parent.parent


def test_dry_run_writes_nothing(tmp_path):
    assert len(vendor(tmp_path, ROOT, "1.0.0", dry_run=True)) == 4
    assert not (tmp_path / ".release-steward").exists()


def test_vendor_and_run(tmp_path):
    paths = vendor(tmp_path, ROOT, "1.0.0")
    assert len(paths) == 4 and all(p.exists() for p in paths)
    assert (tmp_path / ".release-steward" / "VERSION").read_text().strip() == "1.0.0"
    r = subprocess.run([sys.executable, ".release-steward/audit.py", "--help"], cwd=tmp_path,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_revendor_overwrites(tmp_path):
    vendor(tmp_path, ROOT, "1.0.0")
    (tmp_path / ".release-steward" / "audit.py").write_text("#OLDCOPY")
    vendor(tmp_path, ROOT, "1.1.0")
    assert "#OLDCOPY" not in (tmp_path / ".release-steward" / "audit.py").read_text()


def test_templates():
    rp = (ROOT / "templates" / "release-please.yml").read_text()
    va = (ROOT / "templates" / "version-audit.yml").read_text()
    assert "fetch-depth: 0" in rp and "fetch-depth: 0" in va
    assert "needs: audit" in rp and "release-please-action@v5" in rp
    assert "token: ${{ secrets.RELEASE_PLEASE_TOKEN || github.token }}" in rp  # release PRs must trigger CI
    for text in (rp, va):
        for run in re.findall(r"run:(.*?)(?=\n\s*-|\n\S|\Z)", text, re.S):
            assert "${{" not in run
        assert "permissions:" not in text.split("jobs:")[0]
    assert va.index("env:") < va.index("${{ github.event.pull_request.title }}") < va.index("run:")


def test_plugin_version_label(tmp_path):
    (tmp_path / ".claude-plugin").mkdir()
    plugin = tmp_path / ".claude-plugin" / "plugin.json"
    plugin.write_text('{"name": "release-steward"}', encoding="utf-8")
    assert plugin_version(tmp_path) == "unversioned"
    plugin.write_text('{"name": "release-steward", "version": "0.3.0"}', encoding="utf-8")
    assert plugin_version(tmp_path) == "0.3.0"


def test_cli_version_defaults_to_plugin_version(tmp_path):
    subprocess.run([sys.executable, str(ROOT / "scripts" / "vendor.py"), "--target", str(tmp_path)],
                   check=True, capture_output=True)
    assert (tmp_path / ".release-steward" / "VERSION").read_text().strip() == plugin_version(ROOT)
