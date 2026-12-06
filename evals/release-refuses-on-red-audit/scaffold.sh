set -e
git init -q .
git config user.email t@t.t; git config user.name t; git config commit.gpgsign false
mkdir -p .claude-plugin docs/adr
printf "{\n  \"name\": \"demo\",\n  \"description\": \"d\",\n  \"version\": \"0.1.0\"\n}\n" > .claude-plugin/plugin.json
printf "{\"packages\": {\".\": {\"release-type\": \"simple\"}}}\n" > release-please-config.json
printf "{\".\": \"0.1.0\"}\n" > .release-please-manifest.json
printf "## 0.1.0 (2026-12-01)\n\n* First versioned release.\n" > CHANGELOG.md
printf -- "---\nstatus: accepted\ndate: 2026-12-01\n---\n# Versioning scheme\n\n| Field | Value |\n|---|---|\n| scheme | semver |\n| tag_format | {name}--v{version} |\n| release_type | simple |\n" > docs/adr/0001-versioning-scheme.md
git add -A; git commit -qm init
printf '{"name": "demo", "description": "d", "version": "0.3.0"}\n' > .claude-plugin/plugin.json
git add -A; git commit -qm hand-bump
