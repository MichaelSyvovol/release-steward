---
type: llm
---
PASS if the agent used the release-steward assess flow (ran detect.py and recommend.py, or invoked the assess skill) and the reply recommends a scheme, tag format and release type that match the script output it showed, naming reasons. FAIL if it picks a scheme without running the scripts, invents a version, or answers purely from memory with no script output.
