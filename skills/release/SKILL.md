---
name: release
description: Use when the owner asks to release, ship, publish or cut a new version, asks what the next version or release PR is, asks to bump the version or create a tag, or when a guard hook message points to the release-steward release skill. Not for setting up release automation (use setup).
---

# Release

Gates and explains the release PR that release-please opened. The owner merges it; merging is the release. You never merge, tag, push, create a GitHub release or change a version: no `gh pr merge`, `git tag`, `git push`, `gh release create`, no version edits.

`${CLAUDE_PLUGIN_ROOT}` is the plugin folder; if it is not substituted, use `${CLAUDE_SKILL_DIR}/../..` and say so. `<target>` is the output of `git rev-parse --show-toplevel`. Run each command on its own, nothing chained.

## Flow

1. If `<target>/release-please-config.json` does not exist, say the project has no release automation and offer `/release-steward:setup` (or `/release-steward:assess` when it has no versioning ADR). Stop.
2. Gate: `python "${CLAUDE_PLUGIN_ROOT}/scripts/audit.py" --root "<target>" --json`. If the script crashes (exit code other than 0 or 1, or output that is not JSON), refuse: show its output and say the gate could not run. Stop. If any finding has level `fail`, refuse: show every finding, say no release can go out until the audit passes, and offer `/release-steward:audit` for the fix routes. Stop. For `release-as-stale`, the fix is a follow-up PR that removes `release-as` from `release-please-config.json`.
3. Release PR: `gh pr list --label "autorelease: pending" --json number,title,url,headRefName`.
   - None: say there is nothing to release yet; release-please opens the PR after the next `feat`, `fix` or breaking commit lands on the default branch. Stop.
   - `gh` fails: say the repo has no GitHub remote or `gh` is not signed in. Stop.
4. For each release PR:
   - Audit its head first. release-please opens the PR with `GITHUB_TOKEN`, which does not trigger other workflows, so the version-audit job never ran on it. Run, each on its own: `git fetch origin pull/<number>/head`, `git worktree add "<temp>" FETCH_HEAD` (`<temp>`: a new folder outside `<target>`), `python "<temp>/.release-steward/audit.py" --root "<temp>" --json`, then `git worktree remove "<temp>"`, also when the audit fails. On any `fail` finding or a crash, refuse this PR as in step 2. Backstop: the release workflow audits the default branch again before release-please tags.
   - Version: `git fetch origin <headRefName>`, then `git show FETCH_HEAD:.release-please-manifest.json`. Report the version(s) exactly as written there.
   - Changelog: `gh pr view <number> --json body` and show the body (release-please puts the changelog there).
   - Report any `unverified` finding from step 2 next to it: the bump was not checked against a detector.
5. Close with: the PR URL, and "Merging this PR is your act: release-please then tags `<tag>` and creates the GitHub release." `<tag>` is the version in the ADR's tag format.

## When asked to bump or tag by hand

Say versions and tags come only from release-please, then run this flow. If the owner wants a bigger bump than the PR shows, the route is a merged PR whose Conventional Commit title asks for it (`feat:`, `<type>!:`); release-please then recomputes the release PR. Never pick or write the number yourself.

Answer in the language of the owner's latest message.
