---
kind: "report"
title: "Report: How do LLM agents plan multi-step tasks?"
question: "How do LLM agents plan multi-step tasks?"
coverage: "answered"
rounds_covered: 3
status: "complete"
date: "2026-05-12T09:15:00+00:00"
author: "Toby Clemson"
---

## Answer

They decompose the goal into a short hierarchical plan, execute it step by
step, and re-plan a failed sub-goal after writing a reflection on the failure.

## Coverage

Answered from findings 01–03 across both profiles.

## Sources

- [Hierarchical Task Planning for Language Agents](https://doi.org/10.5555/htp.2025) — tier-1 — Journal of Agent Systems
- [Reflexion: Agents that Learn from Failure](https://doi.org/10.5555/reflex.2023) — tier-1 — Advances in Neural Information Processing
