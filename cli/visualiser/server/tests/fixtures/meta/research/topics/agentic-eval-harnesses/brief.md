---
kind: "brief"
title: "Brief: Agentic Evaluation Harnesses"
status: "complete"
date: "2026-04-29T14:02:00+00:00"
author: "Toby Clemson"
source_profiles: ["web", "openalex"]
---

## Subject

Which evaluation harnesses suit coding agents, how they grade open-ended output, and what a run costs.

## Motivation

Accelerator's review agents change between releases with no measure of
whether they got better. A harness would give us that measure.

## Scope

- Harnesses for coding and code-review agents.
- Grading methods for output with no single right answer.
- Out of scope: chat-assistant benchmarks.

## Questions

1. Which evaluation harnesses exist for coding agents?
2. How do harnesses grade open-ended agent output?
3. What does a harness run cost per task?

## Success Criteria

- A shortlist of harnesses we could run locally.
- A per-task cost estimate for a nightly run.
