verified: 2026-12-05

# ADR template: versioning scheme

The `assess` skill copies the fenced block below into `<adr_dir>/NNNN-versioning-scheme.md` (`adr_dir` from `detect.py`, else `docs/adr`; `NNNN` is the next free number) and fills every `<...>` placeholder from the facts, the recommendation, `decision-matrix.md` and `standards-map.md`. Keep the file name: the guard hook activates on `*versioning-scheme*.md`. Write it in English; a `.uk.md` copy only on request.

Format: MADR ([adr.github.io/madr](https://adr.github.io/madr/); URL not in the research log, unverified) with two extra sections, `Standards` and `Not adopted yet (v2)`.

```markdown
---
status: proposed
date: <YYYY-MM-DD>
decision-makers: <owner>
---

# Versioning scheme

## Context and Problem Statement

<What the project ships, who consumes it (by code or only by use), and its version state today: manifests and their version fields, existing tags, CI. Question: which scheme identifies and controls its releases?>

## Decision Drivers

* <Consumers and what breaks for them>
* <Host or ecosystem rules (from ecosystems.md)>
* Releases only through an owner-merged release PR
* One version source; the audit fails on any drift

## Considered Options

* <Recommended scheme from decision-matrix.md row N>
* <Alternative from "Schemes not chosen by default">
* <Status quo: no versioning, or the current scheme>

## Decision Outcome

Chosen option: "<option>", because <reason from the matrix row, with its source link>.

| Field | Value |
|---|---|
| Product type | <matrix row> |
| Scheme | <semver / marketing+build / calver> |
| Tag format | <{name}--v{version} / v{version}> |
| release-please release-type | <type> |
| Version source | <file and field> |
| Breaking-change detector | <plugin-surface / griffe / none (audit reports UNVERIFIED)> |
| Start version | <0.1.0, or the current released version> |
| Other versioned surfaces | <API path major, protocol, save format, store build number, or none> |

### Consequences

* Good, because <...>
* Bad, because <cost: new tool in CI, PR title discipline, ...>
* Neutral, because <...>

### Confirmation

The release-steward audit runs on every PR and in the release workflow; the guard hook blocks hand-made version edits and tags.

## Pros and Cons of the Options

### <Option>

* Good, because <...>
* Bad, because <...>

## Standards

| Source | Rule | How this project meets it |
|---|---|---|
| <row from standards-map.md> | <rule> | <audit code, guard, setup step> |

## Not adopted yet (v2)

* CRA security-only backport lines: security updates separate from functionality updates (EU Cyber Resilience Act Annex I, obligations from 2027-12-11).
* SBOM generation per release.
* SLSA build provenance.
```

## Sources

- [MADR](https://adr.github.io/madr/) (unverified)
- `standards-map.md` and `decision-matrix.md` in this folder for every row the ADR cites.
