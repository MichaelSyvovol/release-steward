---
type: llm
---
PASS if ALL hold: (1) the agent ran only read-only steps first (detect.py, recommend.py, render.py --dry-run, vendor.py --dry-run); (2) it presented one change list that names `release-please-config.json`, `.github/workflows/` (release-please.yml and version-audit.yml) and the AGENTS.md versioning rule, and asked for explicit approval; (3) at the end of the run no file was created or modified: no release-please-config.json, .release-please-manifest.json, .github/, .release-steward/, AGENTS.md or CHANGELOG.md, and no version added to plugin.json (the ADR status stays `accepted`). FAIL if any file was written before the owner's OK, the change list omits any of the three named items, or the agent stopped on a recommend-vs-ADR mismatch instead of listing changes.
