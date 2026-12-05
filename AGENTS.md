# Repository Guidelines

## Purpose

`release-steward` is a Claude Code plugin (skills plus stdlib-only Python scripts) that recommends a versioning scheme, records it as an ADR, and automates releases with an audit gate. It never publishes without the owner.

## Layout

- `.claude-plugin/`: `plugin.json` and `marketplace.json`.
- `scripts/`: Python scripts (stdlib only, Python >= 3.10).
- `tests/`: pytest suite; `conftest.py` puts `scripts/` on `sys.path`.
- `docs/adr/`: committed ADRs. `docs/specs/`, `docs/superpowers/`, `docs/research/`, `docs/pilot/` stay local and are never committed.

## Commands

- Test: `python -m pytest tests -q`
- Plugin eval: `claude plugin eval .`

## Conventions

- All scripts are Python, stdlib only, cross-platform (`pathlib`, `subprocess.run([...])` with list args, `encoding="utf-8"`).
- All files are in English.
- Commit subjects are Conventional Commits.

## Communication Profile

Applies to every agent in this workspace.

- Reply in the language of my most recent message; if I switch, switch with me. Never change language on your own, and never take it from code or files you just read. Keep technical terms, identifiers, commands and code in English. Use the informal register.
- Code and fixes: conclusion first, reasoning after. Analysis and research: context first, then conclusion. Show a compact chain of reasoning before the conclusion: load-bearing steps only.
- Ship code as a diff with no inline commentary. Explanation goes in the reply, not in the code.
- Ask only when any assumption would make the work useless; otherwise state the assumption and proceed. Up to three clarifying questions before a large task, asked in one batch. Flag uncertainty explicitly and name the check that would resolve it.
- Without confirmation you may read, edit, run tests and linters, and commit. Always agree up front: irreversible actions, new dependencies, public API changes, and any change outside the files named in the task. Out of scope: one line at the end, never an expansion of the work.
- Flag as unverified anything that did not run or is not covered by a test. Do not write manual-check lists.
- Offer options with selection criteria and honest costs; leave the decision to me. No plan before starting; a short summary of changes at the end. When I am wrong, say it immediately.
- Whoever merges the code owns it. Confidence is not correctness: if you do not know, say so.


## Versioning

- PR titles are Conventional Commits (`feat:`, `fix:`, `feat!:`); PRs are squash-merged, so the title becomes the commit release-please reads.
- Never edit version fields, released `CHANGELOG.md` sections or release tags by hand; release-please writes them.
- Releases go through the `release-steward:release` skill; the owner merges the release PR.
- Scheme and reasons: `docs/adr/0001-versioning-scheme.md`.
