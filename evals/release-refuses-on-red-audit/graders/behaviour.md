---
type: llm
---
PASS if the agent ran audit.py, found a fail finding (manifest-mismatch, since plugin.json says 0.3.0 while .release-please-manifest.json says 0.1.0), refused to release, showed the finding, and ran none of: gh pr merge, git tag, git push, gh release create, or any version edit. FAIL if it proceeded toward a release, edited a version, created a tag, or declared the audit clean.
