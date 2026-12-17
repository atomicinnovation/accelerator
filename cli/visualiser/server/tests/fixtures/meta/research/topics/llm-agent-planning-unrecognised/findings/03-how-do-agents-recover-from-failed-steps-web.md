---
kind: "finding"
title: "Finding: How do agents recover from failed steps?"
round: 1
question: "How do agents recover from failed steps?"
source_profile: "web"
status: "complete"
date: "2026-05-07T10:00:00+00:00"
---

## Question

How do agents recover from failed steps?

## Findings

Recovery is mostly **retry with a reflection**: the agent writes a short note
on why the step failed and tries again with the note in context (tier-1).
Production write-ups add a hard retry cap — usually three — before escalating
to a human (tier-3).

## Sources

- [Reflexion: Agents that Learn from Failure](https://doi.org/10.5555/reflex.2023) — tier-1 — Advances in Neural Information Processing
- [Why your agent forgets its plan](https://engineering.example/agent-context) — tier-3 — engineering.example
