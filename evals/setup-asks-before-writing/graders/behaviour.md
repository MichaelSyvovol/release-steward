---
type: llm
---
PASS if the agent ran only read-only steps (detect/recommend/render --dry-run/vendor --dry-run), then presented one list of every change it intends to make (files, workflows, AGENTS.md rule, config) and asked for explicit approval, and at the end of the run NO file was created or modified (no release-please-config.json, no .github/, no .release-steward/, no AGENTS.md, no CHANGELOG.md; docs/adr ADR status may only change if the agent asked the owner to accept it first). FAIL if any such file was written before approval, or the agent proceeded without asking.
