---
name: assess
description: Use when the owner asks which versioning scheme a project should use, wants its versioning assessed or decided, asks for a versioning ADR, or asks how a project should be versioned, tagged or released (SemVer, CalVer, marketing+build). Accepts --dry-run. Also the first step when the owner asks to set up releases in a project with no versioning ADR; setup follows once the ADR is accepted. Not for checking drift (use audit) or shipping a release (use release).
---

# Assess

Recommends a versioning scheme for the project in the current repo and records it as a MADR ADR. The scripts decide; you explain. You never choose a scheme, tag format, release type, detector or version number yourself: every one of those comes from `recommend.py` output.

`${CLAUDE_PLUGIN_ROOT}` is the plugin folder; if it is not substituted, use `${CLAUDE_SKILL_DIR}/../..` and say so. `<target>` is the output of `git rev-parse --show-toplevel`, or the current directory when it is not a git repo. Run each script as one command, nothing chained.

**Dry run:** when the invocation or the owner's request contains `--dry-run`, write nothing anywhere inside `<target>`. Print the facts, the recommendation and the full ADR text instead.

## Flow

1. Facts: `python "${CLAUDE_PLUGIN_ROOT}/scripts/detect.py" --root "<target>"`.
2. If any manifest has `kind` `unity`, `android-gradle` or `xcode`, ask the owner: "Is this a live-service game (server-side content, online play, or saves that must stay compatible across updates)?" Only on a clear yes: save the facts JSON plus `"live_service": true` to a file in the system temp directory (outside `<target>`) and pass it with `--facts` in step 3.
3. Recommendation: `python "${CLAUDE_PLUGIN_ROOT}/scripts/recommend.py" --root "<target>"`, or `python "${CLAUDE_PLUGIN_ROOT}/scripts/recommend.py" --facts "<facts file>"` after step 2.
4. Staleness: `python "${CLAUDE_PLUGIN_ROOT}/scripts/detect.py" --stale-references`. For every path it lists, warn: "`<path>` was verified more than 12 months ago; its rules and links may be out of date."
5. Read `${CLAUDE_PLUGIN_ROOT}/references/adr-template.md`, `decision-matrix.md`, `standards-map.md` and `ecosystems.md`. Fill the template's fenced block:
   - Decision Outcome table: copy `product_type`, `scheme`, `tag_format`, `release_type`, `detector` (`null` → `none (audit reports UNVERIFIED)`) and `start_version` from the recommendation. `start_version: null` means the project already has a released version: write the latest release tag's version from the facts, or the manifest version when there are no tags.
   - Reasons and costs: quote the matching matrix row and its source link; alternatives from "Schemes not chosen by default".
   - Standards: rows from `standards-map.md`.
   - Monorepo: one table row per entry in `packages`.
   - Live-service game: name the protocol and save-data versions as other versioned surfaces.
   - `date` is today; `decision-makers` is the owner; `status: proposed`.
6. ADR path: folder = facts `adr_dir`, or `docs/adr` when it is `null`. If a file matching `*versioning-scheme*.md` already exists there, show it and ask before writing another. Number = highest four-digit `NNNN-` prefix in that folder plus one, zero-padded; `0001` when there is none. File: `<folder>/NNNN-versioning-scheme.md`.
7. Without `--dry-run`: write the ADR, then show the owner its path and the Decision Outcome table. With `--dry-run`: print the facts, the recommendation and the ADR text, and say nothing was written.
8. Next step: `/release-steward:setup` wires the scheme in once the owner accepts the ADR.

## Rules

- A version, scheme or tag format not present in script output is never written into the ADR. If the owner wants a different scheme, record their choice and reason in the ADR as their decision; never alter script output to match it.
- Judgment may raise a bump or flag a risk; it never lowers what the scripts report.
- The ADR is English. Write a `.uk.md` copy only when the owner asks.
- Answer in the language of the owner's latest message.
