---
kind: "report"
title: "Report: What limits agent context windows?"
question: "What limits agent context windows?"
coverage: "answered"
rounds_covered: 2
status: "complete"
date: "2026-05-10T09:15:00+00:00"
author: "Toby Clemson"
---

## Answer

Attention, more than raw length: models use the middle of a long context
poorly, so a plan written early is under-used later in a run.

## Coverage

Answered from finding 05 across both profiles.

## Sources

- [Lost in the Middle: How Models Use Long Contexts](https://doi.org/10.5555/litm.2024) — tier-1 — Transactions of the ACL
- [Why your agent forgets its plan](https://engineering.example/agent-context) — tier-3 — engineering.example
