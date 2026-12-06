import pytest

from versions import BUMPS, effective, newer, parse, tag_version, title_bump


@pytest.mark.parametrize("title,body,expected", [
    ("feat(ui)!: drop x", "", "major"),
    ("feat: x", "", "minor"),
    ("fix: x", "", "patch"),
    ("perf: x", "", "patch"),
    ("docs: x", "", "none"),
    ("chore(main): release career-hunter 0.1.0", "", "none"),
    ('Revert "feat: x"', "", None),
    ("update stuff", "", None),
    ("fix: x", "BREAKING CHANGE: y", "major"),
    ("fix: x", "body\n\nBREAKING-CHANGE: y", "major"),
])
def test_title_bump(title, body, expected):
    assert title_bump(title, body) == expected


def test_effective():
    assert effective("major", "0.3.0") == "minor"
    assert effective("major", "1.0.0") == "major"
    assert effective("patch", "0.3.0") == "patch"


def test_newer():
    assert newer("1.0.0", "1.0.0-rc.1")
    assert not newer("0.9.0", "0.10.0")
    assert newer("v1.0.0-rc.2", "1.0.0-rc.1")
    assert not newer("1.0.0", "1.0.0")


def test_parse():
    assert parse("v1.2.3-rc.1") == (1, 2, 3, "rc.1")
    assert parse("1.2.3") == (1, 2, 3, "")
    with pytest.raises(ValueError):
        parse("1.2")


def test_tag_version():
    assert tag_version("career-hunter--v0.1.0") == "0.1.0"
    assert tag_version("name-v1.2.3") == "1.2.3"
    assert tag_version("v2.0.0") == "2.0.0"
    assert tag_version("latest") is None


def test_bumps_order():
    assert BUMPS == ("none", "patch", "minor", "major")


@pytest.mark.parametrize("v", ["01.2.3", "1.02.3", "1.2.03", "1.2.3-01", "1.2.3-rc..1", "1.2.3-", "1.2.3-rc.", "1.2.3+"])
def test_parse_rejects_invalid_semver(v):
    with pytest.raises(ValueError):
        parse(v)


@pytest.mark.parametrize("v", ["0.0.0", "10.20.30", "1.2.3-0", "1.2.3-0a", "1.2.3-rc.10", "1.2.3+001", "1.2.3-x-y.0+b.1"])
def test_parse_accepts_valid_semver(v):
    parse(v)
