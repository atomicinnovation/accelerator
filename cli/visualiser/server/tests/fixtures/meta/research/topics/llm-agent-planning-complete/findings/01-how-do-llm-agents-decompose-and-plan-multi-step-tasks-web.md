---
kind: "finding"
title: "Finding: How do LLM agents decompose and plan multi-step tasks?"
round: 1
depth: 3
question: "How do LLM agents decompose and plan multi-step tasks?"
source_profile: "web"
status: "complete"
date: "2026-05-06T10:00:00+00:00"
---

## Question

How do LLM agents decompose and plan multi-step tasks?

## Findings

Agents plan in one of two shapes. **Plan-then-execute** agents write the
whole plan up front and work through it, re-planning only on failure (tier-1).
**Interleaved** agents decide one step at a time, reasoning between tool calls
(tier-1). Practitioner guides favour a hybrid: a coarse plan of three to seven
steps, each expanded only when reached (tier-2).

Hierarchical decomposition — a goal split into sub-goals, each with its own
short plan — is the most common pattern in the sources, and the one most often
credited with longer task completion (tier-1).

## Sources

- [Hierarchical Task Planning for Language Agents](https://doi.org/10.5555/htp.2025) — tier-1 — Journal of Agent Systems
  - doi: 10.5555/htp.2025
  - published: 2025-03-14
- [Decomposition patterns for agent loops](https://planning-guide.example/decomposition) — tier-2 — planning-guide.example
- [Self-Correcting Planners](https://openalex.org/W3002) — tier-3 (retracted) — Journal of Agent Systems
- [Plan Repair in Practice](https://arxiv.org/abs/2501.01234) — tier-2 (withdrawn) — arXiv
- [Agent planning, merged notes](https://agents.example/planning) — tier-3 (also tier-2, tier-1) — agents.example
- [A planner's field notes](https://notes.example/planner) — tier-2
See also the framework docs.
### Notes
- [Untiered survey](https://survey.example/agents) — tier-4 — survey.example
