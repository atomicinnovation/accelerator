---
kind: "finding"
title: "Finding: What limits agent context windows?"
round: 2
question: "What limits agent context windows?"
source_profile: "openalex"
status: "complete"
date: "2026-05-10T10:00:00+00:00"
---

## Question

What limits agent context windows?

## Findings

Models use information at the start and end of a long context better than
in the middle (tier-1), which explains why restating the plan each step helps.

## Sources

- [Lost in the Middle: How Models Use Long Contexts](https://doi.org/10.5555/litm.2024) — tier-1 — Transactions of the ACL
