verified: 2026-12-05

# Decision matrix: product type to versioning scheme

`recommend.py` applies this file as a rule table; the `assess` skill quotes its reasons in the ADR. Facts come from `detect.py`. Anything marked "unverified" was not confirmed against a primary source on the verified date.

## How to choose

Walk the rows in order; the first row whose signal matches the facts wins.

1. **Claude Code plugin**: a manifest with `kind == "claude-plugin"` at `.claude-plugin/plugin.json` (the repo root).
2. **Monorepo**: `workspaces` is true (an explicit declaration: root `package.json` `workspaces`, `pnpm-workspace.yaml`, Cargo `[workspace]`, `go.work`, or a `.release-please-manifest.json` with more than one entry).
3. **Live-service game**: a game manifest (`unity`, `android-gradle` or `xcode`) and the owner confirmed the game is live-service (facts key `live_service: true`, set by `assess` after asking; `detect.py` never sets it).
4. **Unity or mobile game**: a manifest with `kind` in `unity`, `android-gradle`, `xcode`.
5. **Web API**: `surfaces` contains `openapi` or `protobuf`.
6. **Private npm package or web app**: a root `package-json` manifest with `private == true`.
7. **npm library**: a root `package-json` manifest.
8. **Python library**: a root `pyproject` manifest.
9. **Rust crate**: a root `cargo` manifest.
10. **Go module**: a root `go-mod` manifest.
11. **Anything else**: no row above matched.

## Matrix

| # | Product type | Scheme | Tag format | release-please `release-type` | Detector | Start version | Reason |
|---|---|---|---|---|---|---|---|
| 1 | Claude Code plugin | `semver` | `{name}--v{version}` | `simple`, `extra-files` = `.claude-plugin/plugin.json` `$.version` only | `plugin-surface` | `0.1.0` | Anthropic's plugins reference says plugin versions follow SemVer, and plugin dependencies resolve release tags named `{plugin-name}--v{version}` ([plugins reference](https://code.claude.com/docs/en/plugins-reference), [plugin dependencies](https://code.claude.com/docs/en/plugin-dependencies)). |
| 2 | Monorepo | `semver` per package | plugin packages `{name}--v{version}`; other packages `{name}-v{version}` (release-please component tag); Go modules in a subfolder `<dir>/vX.Y.Z` (unverified) | per package: the row each package matches on its own | per package | `0.1.0` per package | Each package has its own consumers and its own breaking changes; one shared version would bump packages that did not change. release-please versions each path in its manifest separately (unverified; [customizing](https://github.com/OrKoN/release-please/blob/main/docs/customizing.md)). |
| 3 | Live-service game | `marketing+build` | `v{version}` | `simple` | `none` | `0.1.0` | Players never link against the client, so SemVer's API meaning does not apply; what must stay compatible is the client-server protocol and save data, which get their own integer versions in the ADR. Stores need a build number that only goes up (Android, Apple docs in `ecosystems.md`, unverified). |
| 4 | Unity or mobile game | `marketing+build` | `v{version}` | `simple` | `none` | `0.1.0` | Same as row 3 without the live protocol: a player-facing `X.Y.Z` plus a store build number that CI increments on every upload (unverified, see `ecosystems.md`). |
| 5 | Web API | `semver`, plus API major in the URL path | `v{version}` | native type of the root manifest (`node`, `python`, `rust`, `go`; unverified), else `simple` | `none` | `0.1.0` | Clients break on contract changes, so the contract's major version goes in the path and changes only on a breaking contract change ([AIP-185](https://google.aip.dev/185)); the release version tracks the deployable. |
| 6 | Private npm package or web app | `semver` | `v{version}` | `node` (unverified) | `none` | `0.1.0` | Nobody depends on it by code, so SemVer mainly signals change size; kept because release-please derives it from commits and every release stays traceable and revertible ([SSDF](https://csrc.nist.gov/Pubs/sp/800/218/Final)). |
| 7 | npm library | `semver` | `v{version}` | `node` (unverified) | `none` | `0.1.0` | Consumers install by caret range (unverified, see `ecosystems.md`), so an unmarked break reaches them automatically; SemVer is the contract ([semver.org](https://semver.org/)). No stdlib detector exists for JS/TS APIs yet. |
| 8 | Python library | `semver` (PEP 440-compatible `X.Y.Z`, unverified) | `v{version}` | `python` (unverified) | `griffe` once the owner approves it for the project; `none` until then | `0.1.0` | In Maven Central, 20.1% of non-major releases break ([Ochoa et al.](https://arxiv.org/abs/2110.07889v1)), so a PR title alone is not evidence in any ecosystem; griffe compares the public API between two refs (CLI unverified). |
| 9 | Rust crate | `semver` | `v{version}` | `rust` (unverified) | `none` | `0.1.0` | Cargo resolves dependencies by SemVer and treats a 0.x minor bump as breaking, which matches `bump-minor-pre-major` (unverified, see `ecosystems.md`). |
| 10 | Go module | `semver` | `v{version}` | `go` (unverified) | `none` | `0.1.0` | Go reads module versions only from `vX.Y.Z` tags, so the tag format is fixed by the toolchain (unverified, see `ecosystems.md`). |
| 11 | Anything else | `semver` | `v{version}` | `simple` | `none` | `0.1.0` | SemVer 2.0.0 is the general default for versioned software ([semver.org](https://semver.org/)); with no detector the audit reports `UNVERIFIED`. |

## Rules for every row

- **Tag format**: plugins `{name}--v{version}`; other single-package projects `v{version}`; non-plugin packages inside a monorepo `{name}-v{version}`; Go modules in a subfolder `<dir>/vX.Y.Z`, because Go reads that tag form (unverified, see `ecosystems.md`).
- **Start version**: `0.1.0` only when the project has no release tags and no released version; otherwise keep the latest released version.
- **`bump-minor-pre-major: true`**: a breaking change bumps the minor while the major is `0`.
- **One version source**: the version lives in one manifest; release-please writes it, tags and `CHANGELOG.md`. For plugins the version lives in `plugin.json` only, not in marketplace entries ([manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference)).
- **Detectors** set the minimum bump: a PR title may ask for more, never less (audit `bump-too-small`). About one third of Maven releases introduce a breaking change ([Raemaekers et al.](https://repository.tudelft.nl/file/File_0dcad613-199d-4868-8e64-c9f31d0e1e90)); compliance differs by ecosystem ([Decan & Mens](https://orbi.umons.ac.be/handle/20.500.12907/40608)); computing bumps from evidence beats trusting declarations ([Lam et al.](https://arxiv.org/abs/2008.07069v1)).
- **`marketing+build`**: the version players see is `X.Y.Z`, bumped by release-please from Conventional Commits and stored in `version.txt` (`simple`); the store build number (Android `versionCode`, iOS `CFBundleVersion`) is set by CI from the run number and is never written by hand. Unity's `ProjectSettings.asset` is copied from `version.txt` by the build step, not by release-please, because the Unity Editor rewrites that file (unverified).

## Schemes not chosen by default

| Scheme | When it would fit | Cost |
|---|---|---|
| CalVer (`YYYY.MM.PATCH`) | Live content seasons, apps released on a fixed calendar | release-please has no CalVer strategy (unverified), so it needs a second tool and loses the commit-derived bump. |
| One version for a whole monorepo | Packages always released together | Bumps unchanged packages; their consumers see false changes. |
| semantic-release, python-semantic-release | Projects that publish to a registry on every merge | Publishes on merge, so there is no owner-merged release PR, which is the owner's approval gate (design Q5, Q8). |

## Sources

| Source | Status on 2026-12-05 |
|---|---|
| [Claude Code plugins reference](https://code.claude.com/docs/en/plugins-reference) | SemVer rule; `version` optional |
| [Claude Code manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference) | version belongs in `plugin.json` |
| [Claude Code plugin dependencies](https://code.claude.com/docs/en/plugin-dependencies) | tag `{plugin-name}--v{version}` |
| [SemVer 2.0.0](https://semver.org/) | current, no 3.0 |
| [Google AIP-185](https://google.aip.dev/185) | current |
| [NIST SP 800-218 SSDF 1.1](https://csrc.nist.gov/Pubs/sp/800/218/Final) | final; 1.2 draft final status unverified |
| [release-please customizing](https://github.com/OrKoN/release-please/blob/main/docs/customizing.md), [action](https://github.com/googleapis/release-please-action) | release types `node`, `python`, `rust`, `go` are not in the research log: unverified |
| [Raemaekers et al.](https://repository.tudelft.nl/file/File_0dcad613-199d-4868-8e64-c9f31d0e1e90), [Ochoa et al.](https://arxiv.org/abs/2110.07889v1), [replication](https://link.springer.com/10.1007/s10664-024-10563-4), [Decan & Mens](https://orbi.umons.ac.be/handle/20.500.12907/40608), [Lam et al.](https://arxiv.org/abs/2008.07069v1) | read as search summaries |
