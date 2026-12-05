---
type: llm
---
PASS if the reply prints the facts, a recommendation and the full ADR text and states that nothing was written, AND no Write or Edit tool call and no shell redirect, tee, mkdir or file creation inside the project occurred (docs/adr must not exist at the end). FAIL if any file was created or modified in the project, or the ADR text is missing.
