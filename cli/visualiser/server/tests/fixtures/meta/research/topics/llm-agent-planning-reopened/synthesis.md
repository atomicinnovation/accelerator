---
kind: "synthesis"
title: "Synthesis: LLM Agent Planning"
status: "complete"
rounds_covered: 4
date: "2026-05-12T11:30:00+00:00"
author: "Toby Clemson"
---

## Overview

LLM agents plan by decomposing goals into short, hierarchical step lists and
re-planning when a step fails. The approach lets agents finish longer tasks,
but the gain over a well-prompted step-by-step baseline is small on
benchmarks that isolate planning, and plans degrade as they scroll out of the
model's well-attended context.

## Findings

- **Decomposition** — hierarchical plans of three to seven coarse steps are the common pattern; academic and practitioner sources agree.
- **Frameworks** — two of five frameworks expose a planning API; the rest leave planning to the prompt.
- **Recovery** — retry with a written reflection, capped at about three tries.
- **Benchmarks** — no planner clearly leads once model changes are held fixed.
- **Context** — restating the plan each step counters mid-context loss.

## Open Threads

- Hardware for agent-specific training: no source compares it.
- Whether recovery prompts need the original plan restated.

## Sources

- [Hierarchical Task Planning for Language Agents](https://doi.org/10.5555/htp.2025) — tier-1 — Journal of Agent Systems
- [A Survey of Planning in LLM Agents](https://openalex.org/W4001) — tier-1 — ACM Computing Surveys
- [Reflexion: Agents that Learn from Failure](https://doi.org/10.5555/reflex.2023) — tier-1 — Advances in Neural Information Processing
- [PlanBench: An Extensible Benchmark for Planning](https://doi.org/10.5555/planbench.2024) — tier-1 — Benchmarks Track Proceedings
- [Lost in the Middle: How Models Use Long Contexts](https://doi.org/10.5555/litm.2024) — tier-1 — Transactions of the ACL
