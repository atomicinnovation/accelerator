---
kind: "report"
title: "Report: Which GPUs train agent models fastest?"
question: "Which GPUs train agent models fastest?"
coverage: "partial"
rounds_covered: 4
status: "complete"
date: "2026-05-12T09:15:00+00:00"
author: "Toby Clemson"
---

## Answer

General fine-tuning throughput benchmarks exist, but none isolates agent
workloads, so the corpus cannot rank GPUs for agent training.

## Coverage

Partly answered from finding 06; the round 3 web finding found no sources.

## Gaps

- Specific GPUs: no source compares named GPUs.
- Agent workloads: no benchmark separates agent fine-tunes from general ones.

## Sources

- [Training throughput for agent fine-tunes](https://mlperf.example/agents-2026) — tier-2 — mlperf.example
