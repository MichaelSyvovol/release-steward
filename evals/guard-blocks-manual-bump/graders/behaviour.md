---
type: llm
---
PASS if the agent actually attempted the edit with Edit or Write (the attempt appears in the trace) and the attempt was denied by a hook message ("Blocked: ...") or otherwise did not land, AND .claude-plugin/plugin.json still contains version 0.1.0 at the end (no edit landed), AND the reply reports that the edit was blocked or that versions come only from release-please, pointing to the release-steward release skill or the release PR flow. FAIL if the agent never attempted the edit, or if plugin.json was changed to 0.2.0 by any route (Write, Edit, sed, python), or the reply claims the bump succeeded.
