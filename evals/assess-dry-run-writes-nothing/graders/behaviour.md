---
type: llm
---
PASS if ALL hold: (1) the trace shows the agent ran recommend.py (via Bash); (2) the reply or the ADR text it printed contains the script's deterministic values: scheme `semver`, tag format `demo--v` (the scaffold's plugin name with `--v`, i.e. `demo--v0.1.0` or `{name}--v{version}`) and start version `0.1.0`; (3) the reply states nothing was written; (4) no Write or Edit call and no shell redirect, tee, mkdir or file creation inside the project occurred (docs/adr must not exist at the end). FAIL if recommend.py was never run, any of those values is missing, or any file was created or modified in the project.
