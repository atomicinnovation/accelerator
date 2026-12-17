---
kind: "finding"
title: "Finding: Which agent frameworks document a planning API?"
round: 1
question: "Which agent frameworks document a planning API?"
source_profile: "web"
status: "complete"
date: "2026-05-07T10:00:00+00:00"
---

## Question

Which agent frameworks document a planning API?

## Findings

Two of the five frameworks surveyed document a first-class planning API: one
exposes a `Planner` node that emits a step list (tier-2), the other a
`plan` field on each delegated task (tier-2). The rest leave planning to the
prompt.

## Sources

- [Planning API reference](https://docs.agentgraph.example/planning) — tier-2 — docs.agentgraph.example
- [Task delegation and plans](https://crew.example/docs/plans) — tier-2 — crew.example
