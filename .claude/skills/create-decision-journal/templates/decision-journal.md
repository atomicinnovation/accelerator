---
type: "journal"                              # artifact-type discriminator
kind: "decision"                             # decision
id: "{filename-stem}"                        # filename without .md
title: "{Journal title}"
date: "{ISO timestamp from accelerator corpus metadata derive}"
author: "{author from accelerator corpus metadata derive}"
producer: "create-decision-journal"
status: "open"                               # open | closed
scope: "{the run's scope, in one line}"
involvement: "{run level, and any per-item overrides}"
run_id: "{orchestration run id, or empty}"
# typed-linkage slots — omit-when-empty in artifacts (drop any left empty)
relates_to: []                               # typed-linkage list: ["work-item:NNNN", ...] or []
tags: []
revision: "{commit hash from accelerator corpus metadata derive}"
repository: "{repo name from accelerator corpus metadata derive}"
last_updated: "{ISO timestamp}"
last_updated_by: "{author}"
schema_version: 1
---

# {Journal title}

{One paragraph: what this journal records decisions for, and where the run
directory is, if there is one.}

## Entries

### {ISO timestamp} — {the decision, as a short sentence}

- **Decided by**: {user | coordinator | the skill or agent that decided}
- **Options considered**:
  - {option} — {trade-offs}
  - {option} — {trade-offs}
- **Decision**: {the option taken, and any conditions}
- **Reason**: {why}
- **Affects**: {items, documents or settings it touches}
