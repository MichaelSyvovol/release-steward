---
name: setup
description: Use when the owner asks to set up releases, release automation or automatic versioning, to wire in or adopt a versioning scheme, or to add release-please, the version audit CI job or squash-only merging. Also the step after assess once its ADR is accepted. Never in a dry run.
---

# Setup

Wires the scheme recorded in the project's versioning ADR into the repo: version field, vendored audit, workflows, an `AGENTS.md` rule, release-please config. Every version and config value comes from the scripts; you never pick one.

`${CLAUDE_PLUGIN_ROOT}` is the plugin folder; if it is not substituted, use `${CLAUDE_SKILL_DIR}/../..` and say so. `<target>` is the output of `git rev-parse --show-toplevel`. Run each script as one command, nothing chained.

## Refuse when

- The invocation or request contains `--dry-run`: say setup always writes, and offer `/release-steward:assess --dry-run` for a preview.
- No `*versioning-scheme*.md` exists in the facts' `adr_dir` (or `docs/adr`): say the scheme is not decided yet and run the `assess` skill (`/release-steward:assess`) first; come back here once its ADR is accepted.
- Monorepo (`tag_format` `per-package`) where any package already has a version in the facts' `manifests` or any release tag exists in the facts' `tags`: say the v1 renderer cannot map per-package versions (it starts every package at `0.1.0`), so it would overwrite released versions. Stop without writing.
- The ADR's front matter `status` is not `accepted`. If it is `proposed`, ask the owner to accept the decision; on a clear yes, change `status: proposed` to `status: accepted`, which is the only edit setup makes to the ADR. Any other answer or status: stop.

## 1. Collect (read-only)

1. `python "${CLAUDE_PLUGIN_ROOT}/scripts/detect.py" --root "<target>"` and `python "${CLAUDE_PLUGIN_ROOT}/scripts/recommend.py" --root "<target>"`. If its `scheme`, `tag_format` or `release_type` disagrees with the ADR's Decision Outcome table, stop and show both.
2. `<name>`: the `name` of the root manifest in the facts (`.claude-plugin/plugin.json` for plugins). `<current>`, single-package projects only: the ADR's Start version (the recommendation's `start_version`, or the ADR's value when that is `null`). Pass it: once write step 1 puts the version into the manifest, `render.py` sees a released project and has no start version of its own. Monorepos (`tag_format` `per-package`): never pass `--current`; v1 starts every package at `0.1.0` in `.release-please-manifest.json`.
3. Config preview: `python "${CLAUDE_PLUGIN_ROOT}/scripts/render.py" --root "<target>" --name "<name>" --dry-run`, plus `--current "<current>"` for single-package projects only.
4. Vendor preview: `python "${CLAUDE_PLUGIN_ROOT}/scripts/vendor.py" --target "<target>" --dry-run`. Do not pass `--version`: the script labels the copy with this plugin's own version, or `unversioned`.
5. GitHub: `gh repo view --json nameWithOwner,visibility,defaultBranchRef`. If it fails, the repo has no GitHub remote (or `gh` is not signed in): skip both repo-settings steps and say so.

## 2. Show the owner, then wait

One message listing every change, then wait for an explicit OK. Approval of the list does not cover items marked "separate yes".

- **Files** (create or modify), in write order:
  1. Version source, only when `start_version` is not `null`: plugins add `"version": "<start_version>"` to `.claude-plugin/plugin.json`; other `release_type: simple` projects create `version.txt` with `<start_version>`; native types add the version field to the root manifest if it has none (Go: none, tags only). Monorepo: the same per path in `packages`. Do not create or edit `CHANGELOG.md`: release-please creates it with the first release.
  2. `.release-steward/` files from the vendor preview.
  3. `.github/workflows/release-please.yml` and `.github/workflows/version-audit.yml`.
  4. `AGENTS.md` (append the rule below; create the file if absent).
  5. `release-please-config.json` and `.release-please-manifest.json` with the preview's content. Monorepo: say that v1 sets every package to `0.1.0`.
- **Actions added to CI:** `googleapis/release-please-action@v5`, `actions/checkout@v7`, `actions/setup-python@v7`.
- **griffe** (separate yes), only when `detector` is `griffe`: a CI step that installs `griffe` and compares the public API with the PR's base. Without a yes, the audit reports `UNVERIFIED` for this project.
- **Repo setting** (separate yes): squash-only merge on `<nameWithOwner>`, with the PR title and body as the squash commit's title and message, so the audited Conventional Commit title becomes the commit release-please reads. Or: "skipped: no GitHub remote".
- **Repo setting** (separate yes): allow GitHub Actions to create pull requests on `<nameWithOwner>`, so release-please can open the release PR. Or: "skipped: no GitHub remote".
- **Release PR token** (owner action, no write by you): release-please opens the release PR with `GITHUB_TOKEN`, and events made with that token start no workflows, so the release PR gets no CI and required checks never report. The workflow uses the secret `RELEASE_PLEASE_TOKEN` when it exists. Tell the owner to create a fine-grained personal access token (resource owner: the repo owner; only the repos that use release-please; permissions Contents, Pull requests and Issues: read and write; an expiry date they will renew) and save it as the repository secret `RELEASE_PLEASE_TOKEN` (repo Settings → Secrets and variables → Actions). Never ask for the token value or handle it yourself. Without the secret, release-please still works and release PRs need an admin merge.

## 3. Write, in this order

The guard hook activates once `release-please-config.json` exists next to the ADR and then blocks version edits, so the config files go last.

1. Version source as listed.
2. `python "${CLAUDE_PLUGIN_ROOT}/scripts/vendor.py" --target "<target>"`
3. Copy `${CLAUDE_PLUGIN_ROOT}/templates/release-please.yml` and `${CLAUDE_PLUGIN_ROOT}/templates/version-audit.yml` into `<target>/.github/workflows/` unchanged, except `branches: [main]` becomes the default branch from step 1.5. With the griffe yes, append to the `audit` job of `version-audit.yml` (run `griffe check --help` first; the flag is unverified):
   ```yaml
         - run: pip install griffe
         - env:
             BASE_REF: ${{ github.base_ref }}
           run: griffe check <python package name> --against "origin/$BASE_REF"
   ```
4. Append to `AGENTS.md`:
   ```markdown
   ## Versioning

   - PR titles are Conventional Commits (`feat:`, `fix:`, `feat!:`); PRs are squash-merged, so the title becomes the commit release-please reads.
   - Never edit version fields, released `CHANGELOG.md` sections or release tags by hand; release-please writes them.
   - Releases go through the `release-steward:release` skill; the owner merges the release PR.
   - Scheme and reasons: `<ADR path>`.
   ```
5. `python "${CLAUDE_PLUGIN_ROOT}/scripts/render.py" --root "<target>" --name "<name>"`, plus `--current "<current>"` for single-package projects only. The config carries `release-as` for every package whose tag does not exist yet, so the first release is exactly the manifest version; `audit` fails with `release-as-stale` once that tag exists, and the owner then removes `release-as` in a follow-up PR.
6. With the squash-only yes: `gh api -X PATCH repos/{owner}/{repo} -F allow_merge_commit=false -F allow_rebase_merge=false -F allow_squash_merge=true -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=PR_BODY`
7. With the Actions-PR yes: `gh api -X PUT repos/{owner}/{repo}/actions/permissions/workflow -F can_approve_pull_request_reviews=true`. The endpoint and field are unverified until the first real run: if the call fails or release-please still cannot open its PR, say so and point the owner to Settings > Actions > General > "Allow GitHub Actions to create and approve pull requests".
8. Visibility `PUBLIC`: offer to make the `audit` check required (separate yes). `PRIVATE`: say branch protection is unavailable on a free private repo, so the CI check is advisory and `/release-steward:release` is the gate.

## 4. Finish

Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/audit.py" --root "<target>"` and show its output. List the files written. Do not commit or push: the owner lands these changes as one PR titled `chore: adopt release-steward versioning`.

## Rules

- Never write a version that is not `start_version`, `<current>` or script output; never pass `--version` to `vendor.py`.
- If a write fails midway, stop and report what was written; do not continue past a missing step, because the guard locks version fields once the config exists.
- Answer in the language of the owner's latest message.
