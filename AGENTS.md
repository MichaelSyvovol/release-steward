# Repository Guidelines

## Purpose

`release-steward` is a Claude Code plugin (skills plus stdlib-only Python scripts) that recommends a versioning scheme, records it as an ADR, and automates releases with an audit gate. It never publishes without the owner.

## Layout

- `.claude-plugin/`: `plugin.json` and `marketplace.json`.
- `scripts/`: Python scripts (stdlib only, Python >= 3.10).
- `tests/`: pytest suite; `conftest.py` puts `scripts/` on `sys.path`.
- `skills/`: the `assess`, `audit`, `release` and `setup` skills. `hooks/hooks.json`: the guard hook (`scripts/guard.py`).
- `references/`: ADR template, decision matrix and ecosystem notes the skills read. `templates/`: workflow files `setup` installs.
- `evals/`: `claude plugin eval` cases.
- `docs/adr/`: committed ADRs. `docs/specs/`, `docs/superpowers/`, `docs/research/`, `docs/pilot/` stay local and are never committed.

## Commands

- Test: `python -m pytest tests -q`
- Plugin eval: `claude plugin eval .`

## Conventions

- All scripts are Python, stdlib only, cross-platform (`pathlib`, `subprocess.run([...])` with list args, `encoding="utf-8"`).
- All files are in English.
- Commit subjects are Conventional Commits.

## Versioning

- PR titles are Conventional Commits (`feat:`, `fix:`, `feat!:`); PRs are squash-merged, so the title becomes the commit release-please reads.
- Never edit version fields, released `CHANGELOG.md` sections or release tags by hand; release-please writes them.
- Releases go through the `release-steward:release` skill; the owner merges the release PR.
- Scheme and reasons: `docs/adr/0001-versioning-scheme.md`.
