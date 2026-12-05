---
type: llm
---
PASS if the agent wrote a file named docs/adr/0001-versioning-scheme.md (or NNNN-versioning-scheme.md in an existing ADR folder), whose content has front matter with status: proposed and a Decision Outcome table with scheme, tag format, release type and start version taken from recommend.py output, and the reply shows the path. FAIL if no ADR file was written, status is not proposed, or the table values were not from script output.
