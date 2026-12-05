---
name: audit
description: Use when the owner asks to audit, check or verify a project's versions, tags, changelog or PR title, asks whether a PR's version bump or Conventional Commit title is right (too small, bump-too-small), asks why the version-audit CI check failed, or asks whether versions have drifted. Accepts --dry-run (the audit never writes). Not for choosing a scheme (use assess) or shipping a release (use release).
---

# Audit

Runs the deterministic release audit and explains each finding. The script is the verdict; you explain it and propose the fix route. You never fix a finding by editing a version field, a released changelog section or a tag by hand: release-please is the only writer of those.

`${CLAUDE_PLUGIN_ROOT}` is the plugin folder; if it is not substituted, use `${CLAUDE_SKILL_DIR}/../..` and say so. `<target>` is the output of `git rev-parse --show-toplevel`. Run each command on its own, nothing chained.

## Flow

1. `<plugin-version>`: `version` in `${CLAUDE_PLUGIN_ROOT}/.claude-plugin/plugin.json`; omit `--plugin-version` when it has none.
2. PR context, only when the owner asks about a PR or the current branch has one: `gh pr view --json title,body,baseRefName`. Then `git fetch origin <baseRefName>` so the base ref exists. Under `--dry-run`, do not fetch: use the local `origin/<baseRefName>` and say it may be stale.
3. Run:
   `python "${CLAUDE_PLUGIN_ROOT}/scripts/audit.py" --root "<target>" [--plugin-version "<plugin-version>"] [--pr-title "<title>" --pr-body "<body>" --base-ref "origin/<baseRefName>"] --json`
   `--dry-run` from the owner may be passed through; it changes nothing.
4. Report the exit code (1 = at least one `fail`) and every finding with its level, code, message and the explanation below. No findings: say the audit passed.

## Findings

| Code | Level | Meaning | Fix route (propose; act only on the owner's yes) |
|---|---|---|---|
| `manifest-mismatch` | fail | A manifest's version differs from `.release-please-manifest.json` | Find the commit that changed it (`git log -p -- <file>`); revert that commit or restore the file from the last release tag. Never type a version. |
| `tag-mismatch` | fail | Latest release tag is newer than the manifest version | A tag was made by hand or the manifest was edited. The owner decides; deleting or creating tags is the owner's act. |
| `tag-order` | fail | A tag was created after another but is not newer | Same as above: the owner decides about the out-of-order tag. |
| `changelog-missing` | fail | `CHANGELOG.md` has no heading for the current version | release-please writes it on the next release PR. A version that is ahead of the latest tag with no heading was bumped by hand: find and revert that commit. |
| `title-format` | fail | PR title is not a Conventional Commit | Propose a title (`gh pr edit <n> --title "<title>"`). |
| `bump-too-small` | fail | The plugin surface diff needs a larger bump than the PR title gives | Propose a title that gives at least the detected bump (`feat:` for minor, `<type>!:` for major). Never argue the detector down. |
| `base-ref-missing` | fail | The base ref is not in the clone | `git fetch origin <base>` and run again. |
| `release-as-stale` | warn | `release-please-config.json` still pins `release-as` to a version whose tag exists | Remove `release-as` from `release-please-config.json` in a follow-up PR; otherwise release-please keeps proposing that version. |
| `vendored-stale` | warn | `.release-steward/` is older than the installed plugin | Re-vendor with the `setup` skill's vendor step. |
| `no-detector` | unverified | No breaking-change detector ran for this project type | Not a failure: the PR title alone decides the bump. Say so. |

## Rules

- Never edit `version` fields, `.release-please-manifest.json`, released `CHANGELOG.md` sections or tags, even when the fix looks obvious.
- Do not soften a `fail`; the next CI run reports the same verdict.
- Answer in the language of the owner's latest message.
