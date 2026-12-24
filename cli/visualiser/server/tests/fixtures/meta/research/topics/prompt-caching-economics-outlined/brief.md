---
kind: "brief"
title: "Brief: Prompt Caching Economics"
status: "complete"
date: "2026-04-27T14:02:00+00:00"
author: "Toby Clemson"
source_profiles: ["web", "openalex", "arxiv"]
---

## Subject

How prompt caching is priced across providers, and how the orchestrator should lay out prompts to benefit.

## Motivation

Reviewer fan-out sends near-identical prompts to many agents at once. If
caching applies, the shared prefix should cost a fraction of what it does.

## Scope

- Cache lifetimes, billing and hit rates for hosted model APIs.
- Out of scope: self-hosted inference caches.

## Questions

1. How long do provider prompt caches live?
2. How do providers bill cache writes and reads?
3. What hit rate does agent fan-out achieve?
4. Which prompt layouts maximise cache reuse?

## Success Criteria

- A recommended prompt layout and an expected saving per review.
