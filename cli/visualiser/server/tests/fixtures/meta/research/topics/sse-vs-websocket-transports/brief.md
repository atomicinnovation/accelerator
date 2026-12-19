---
kind: "brief"
title: "Brief: SSE vs WebSocket Transports"
status: "complete"
date: "2026-04-21T14:02:00+00:00"
author: "Toby Clemson"
source_profiles: ["web", "openalex"]
---

## Subject

Whether the visualiser's live-update channel should use server-sent events or WebSockets.

## Motivation

The visualiser pushes file-change events to the browser. SSE is in place
today; we want to know whether reconnect behaviour, proxies or browser limits
argue for a switch before the API is frozen.

## Scope

- One-way server-to-browser updates on localhost and behind corporate proxies.
- Reconnect semantics, per-origin connection limits and message ordering.
- Out of scope: bidirectional collaboration features.

## Questions

1. How do SSE and WebSocket reconnects differ?
2. Do corporate proxies buffer or drop either transport?
3. What per-origin connection limits do browsers enforce?

## Success Criteria

- A recommendation with the conditions under which it would change.
