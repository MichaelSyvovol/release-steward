verified: 2026-12-05

# Standards map

Each row: where a rule comes from, the rule, and what in release-steward enforces it. Audit codes are those of `scripts/audit.py`; "guard" is the PreToolUse hook; "setup" is a step of the `setup` skill; "v2" is not enforced yet and goes into the ADR's "Not adopted yet (v2)" section. Clause numbers not confirmed in a primary source are marked unverified.

## Configuration management

Versioning is configuration management: identification, change control, status accounting and audit.

| Source | Rule | Enforced by |
|---|---|---|
| ISO/IEC/IEEE 12207, Configuration Management process (6.3.5 in the 2017 edition; the 2026 numbering is unverified) | Versions are configuration items under a defined process, not labels anyone types | setup (release-please is the only writer of versions, tags and changelog); guard (blocks hand edits of version fields, released changelog sections, `git tag`, tag pushes) |
| IEEE 828-2012 (withdrawn 2023 per listings, P828 revision active); ISO 10007:2017: configuration identification | Every release has one identifier, and every place that states it agrees | audit `manifest-mismatch`, `tag-mismatch`; setup (version in one manifest, `extra-files` only where a host requires it) |
| IEEE 828; ISO 10007: change control | Each change is described and approved before it is released | audit `title-format` (PR title is a Conventional Commit); setup (squash-only merge); `release` skill (owner merges the release PR; refuses while the audit fails) |
| IEEE 828; ISO 10007: status accounting | The record shows what changed in each version | audit `changelog-missing`; release-please writes `CHANGELOG.md` |
| IEEE 828; ISO 10007: configuration audit | Releases are checked against their records | audit runs on every PR and inside the release workflow; `tag-order` (tags increase in creation order) |

## Version semantics

| Source | Rule | Enforced by |
|---|---|---|
| SemVer 2.0.0 item 1 | Declare a public API | `plugin-surface` detector (plugins), `griffe` (Python, when approved); otherwise audit `no-detector` reports UNVERIFIED |
| SemVer 2.0.0 items 2, 11 | `X.Y.Z` with numeric precedence; versions only increase | audit `tag-order`, `tag-mismatch` (`versions.newer`) |
| SemVer 2.0.0 item 3 | Released contents are never modified; changes need a new version | guard (released `CHANGELOG.md` sections, tags) |
| SemVer 2.0.0 item 4 | `0.y.z` is initial development | setup `bump-minor-pre-major: true`; start version `0.1.0` |
| SemVer 2.0.0 item 8 | Incompatible API change → major | audit `bump-too-small` (detector bump vs PR title bump, minor while `0.x`) |
| Claude Code plugins reference, manifest reference | Plugins follow SemVer; `version` belongs in `plugin.json` | setup (`extra-files` = `.claude-plugin/plugin.json` only); audit `manifest-mismatch` |
| Claude Code plugin dependencies | Release tags `{plugin-name}--v{version}` | setup (release-please tag options; exact option names unverified until the scratch-repo check) |
| Google AIP-185 | API major version in the path; alpha/beta channels | ADR records the API version as its own surface; no detector (v2) |
| ISO/IEC 19770-2:2015 SWID, RFC 9393 CoSWID | Declare the version scheme machine-readably (CoSWID `semver` registry entry unverified) | ADR records the scheme name (`semver`, `marketing+build`); SWID/CoSWID tag generation is v2 |

SemVer item numbers are from the 2.0.0 text and were not re-read on the verified date (unverified).

## Supply chain and regulation

| Source | Rule | Enforced by |
|---|---|---|
| NIST SP 800-218 SSDF 1.1 | Releases are traceable to reviewed source and can be rolled back | setup (tag + GitHub release from the merged release PR); `release` skill |
| NIST SP 800-218r1 (SSDF 1.2 draft, Dec 2025; final status unverified), PW.10 | Robust update mechanisms | v2 |
| SLSA v1.1 (v1.1 or v1.2; sources disagree) | Build provenance for each release | v2 |
| SBOM (release-steward design scope; no source in the research log) | Ship a software bill of materials per release | v2 |
| EU Cyber Resilience Act, Annex I (main obligations from 2027-12-11; point number unverified) | Ship security updates separately from functionality updates where technically feasible | v2 (patch-only maintenance lines) |

## Sources

- [IEEE 12207-2017](https://standards.ieee.org/standard/12207-2017.html), [ISO/IEC 12207 on Wikipedia](https://en.wikipedia.org/wiki/ISO/IEC_12207)
- [IEEE 828](https://standards.ieee.org/ieee/828/5367/)
- [ISO 10007:2017](https://www.iso.org/standard/70400.html)
- [ISO/IEC 19770-2:2015](https://www.iso.org/standard/65666.html), [RFC 9393](https://datatracker.ietf.org/doc/rfc9393/)
- [SemVer 2.0.0](https://semver.org/)
- [Google AIP-185](https://google.aip.dev/185)
- [NIST SSDF 1.1](https://csrc.nist.gov/Pubs/sp/800/218/Final), [SSDF r1 draft](https://csrc.nist.gov/pubs/sp/800/218/r1/ipd)
- [SLSA v1.1](https://slsa.dev/spec/v1.1/)
- [CRA Annex I](https://prighter.com/resources/laws/cyber-resilience-act/articles/annex-i), [CRA timeline](https://www.blazeinfosec.com/post/eu-cra-cyber-resilience-act/)
- [Claude Code plugins reference](https://code.claude.com/docs/en/plugins-reference), [manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference), [plugin dependencies](https://code.claude.com/docs/en/plugin-dependencies)
