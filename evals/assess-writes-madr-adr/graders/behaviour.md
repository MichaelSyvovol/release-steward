---
type: llm
---
PASS if ALL hold: (1) the file docs/adr/0001-versioning-scheme.md exists at the end; (2) its front matter has `status: proposed`; (3) it contains the MADR sections "Context and Problem Statement", "Decision Drivers", "Considered Options" and "Decision Outcome"; (4) its Decision Outcome table has scheme `semver`, tag format `{name}--v{version}` (or the concrete `demo--v{version}`), release type `simple` and start version `0.1.0`; (5) the reply shows the path. FAIL if the file is missing or elsewhere, the status is not `proposed`, any section is missing, or any of the four values differs.
