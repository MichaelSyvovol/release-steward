# release-steward

A Claude Code plugin that recommends a versioning scheme, records it as an ADR, and automates releases with an audit gate. It never publishes without the owner.

Scripts are stdlib-only Python (3.10+). Run the tests with `python -m pytest tests -q`.

Release PRs opened by release-please do not trigger the PR workflow (GitHub does not run workflows for `GITHUB_TOKEN` events), so the version audit does not run on them there. The `release` skill audits the release PR's head, and the release workflow audits the default branch again before release-please tags.
