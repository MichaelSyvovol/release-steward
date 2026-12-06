# release-steward

![release-steward banner](assets/github-social-preview.jpg)

A Claude Code plugin that recommends a versioning scheme for a project, records the decision as an ADR, and automates releases with an audit gate. Versions, tags and changelogs come from release-please; the owner approves every release by merging its release PR. The plugin never publishes on its own.

## Install

In Claude Code 2.1.275 or later:

```
/plugin install release-steward --marketplace MichaelSyvovol/release-steward
```

On older versions: `/plugin marketplace add MichaelSyvovol/release-steward`, then `/plugin install release-steward@release-steward`.

The scripts need Python 3.10 or newer (`python3` or `python` on `PATH`) and use only the standard library. `git` is required; `gh` is used for GitHub settings and release PRs.

## Skills

| Skill | Ask for | What it does |
|---|---|---|
| `assess` | "What versioning should this project use?" | Detects the product type, picks a scheme from the [decision matrix](references/decision-matrix.md), and writes a MADR ADR (`docs/adr/0001-versioning-scheme.md`, status `proposed`). Supports `--dry-run`. |
| `setup` | "Set up releases" | Runs once the ADR is accepted. It adds the version to one manifest, vendors the audit into `.release-steward/`, adds the release-please and version-audit workflows, adds a versioning rule to `AGENTS.md`, and renders the release-please config. It shows the full change list and asks before writing anything or changing any repository setting. |
| `audit` | "Is this PR's version bump right?" | Checks that manifests, tags and the changelog agree, that the PR title is a Conventional Commit, and that the bump is at least what the plugin-surface detector finds. |
| `release` | "Cut a release" | Finds the open release PR, audits its head, and explains what it will publish. It never merges, tags or pushes. |

In repositories that have adopted the plugin, a PreToolUse hook blocks hand-made version bumps, tags and edits to released changelog sections. The hook is best effort; the CI audit is the backstop.

## How a release works

1. PRs are squash-merged. The PR title is a Conventional Commit and decides the bump: `fix` gives a patch, `feat` a minor, `!` a major, and breaking changes bump the minor while the version is `0.x`.
2. The version-audit workflow checks each PR.
3. release-please keeps a release PR open with the next version and changelog.
4. The owner merges the release PR. The release workflow audits the default branch, then release-please tags it (plugins use `{name}--v{version}`) and creates the GitHub release.

Release PRs opened by release-please do not trigger the PR workflow, because GitHub does not run workflows for `GITHUB_TOKEN` events. The `release` skill audits the release PR's head, and the release workflow audits the default branch again before release-please tags.

## Sources

The schemes follow SemVer 2.0.0, the Claude Code plugin reference (SemVer, `{plugin-name}--v{version}` dependency tags), Google AIP-185 for API versions, configuration-management practice (ISO/IEC/IEEE 12207, ISO 10007), and NIST SSDF for traceable releases. The [decision matrix](references/decision-matrix.md) and the [standards map](references/standards-map.md) cite them for each rule.

## Development

```
python -m pytest tests -q
python .release-steward/audit.py --root .
claude plugin validate .
```

This repository uses its own scheme: see [ADR 0001](docs/adr/0001-versioning-scheme.md).

## License

[MIT](LICENSE). To report a security issue, see [SECURITY.md](SECURITY.md).
