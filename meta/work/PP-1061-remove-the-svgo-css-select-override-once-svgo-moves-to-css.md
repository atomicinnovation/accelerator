---
type: "work-item"
id: "PP-1061"
external_id: "PP-1061"
aliases: ["draft-hkwmxc"]
title: "Remove the svgo css-select override once svgo moves to css-select 7"
date: "2026-12-22T22:04:39+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "low"
derived_from: ["plan:2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories"]
relates_to: ["work-item:PP-1060", "work-item:PP-1055"]
tags: ["docs", "dependencies", "svgo", "css-select"]
last_updated: "2027-01-01T16:04:50+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1061: Remove the svgo css-select override once svgo moves to css-select 7

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

PP-1060 cleared the `domutils` advisories by replacing the flat `svgo`
override in `docs-site/package.json` with one scoped to `svgo@4.1.0` that
moves the `css-select` `svgo` uses from `^6` to `^7.0.0`. The same override
later took `css-what` from `^7` to `^8.1.0`, to clear the `css-what`
advisories. The override is a workaround for `svgo@4.1.0` declaring
`css-select ^6.0.0` and `css-what ^7.0.0`; once a released `svgo` declares
any other range for either, the override should be removed or revisited, so
the docs tree follows what `svgo` itself declares again.

## Context

`svgo@4.1.0` depends on `css-select ^6.0.0`, which depends on
`domutils ^3`, the release line GHSA-42h4-gpjh-8xhf and GHSA-67qx-9g9r-35qr
were published against. It also depends on `css-what ^7.0.0`, whose 7.0.0
Dependabot reports three advisories for. The override is now

```json
"svgo@4.1.0": {
  "css-select": "^7.0.0",
  "css-what": "^8.1.0"
}
```

which locks `css-select@7.0.0` and with it `domutils@4.1.2`,
`dom-serializer@3.2.0`, `domhandler@6.0.1`, `domelementtype@3.0.0` and one
`css-what@8.1.0` beneath `svgo` only. The docs build loads none of these
packages (Astro calls `svgo` only when an `svgOptimizer` is configured, and
none is), so the override changes no page. `svgo` still resolves to 4.1.0
through `astro`'s own `svgo ^4.1.0`, its only dependent.

Dependabot raises no version-update pull requests for a transitive package
such as `svgo`'s `css-select`, so nothing will prompt for this removal: it
needs a periodic check of `npm view svgo dependencies`. Because the
override is scoped to `svgo@4.1.0`, it stops applying once the locked
`svgo` moves; if that `svgo` still declares `css-select ^6`, `domutils`
falls back to 3.x and the docs audit fails, which also prompts this
item. `css-what` falls back to 7.x in the same way.

## Requirements

- Periodically run `npm view svgo dependencies` (for example when
  touching `docs-site` dependencies, or during routine dependency
  maintenance) and compare its `css-select` range with `^6.0.0` and its
  `css-what` range with `^7.0.0`.
- If the docs audit fails on `domutils` because the locked `svgo` moved
  past 4.1.0 and the scoped override lapsed, take this item up then.
- Once a released `svgo` declares a `css-select` range other than `^6`:
  - if that range admits a `css-select` release whose `domutils` is
    `>=4.1.0`, remove the `svgo@4.1.0` override and re-lock, so the lock
    resolves `css-select` through `svgo`'s own declaration;
  - otherwise, revisit the override: keep, narrow or replace it, and
    record why.
- Keep the `css-what` line for as long as `svgo` declares a range that
  admits no `css-what` from 8.1.0 on, whatever happens to `css-select`.
- Leave `docs-site/audit-ignores.toml` empty; the removal must not bring
  back any high or critical advisory.

## Acceptance Criteria

- [ ] Given a released `svgo` that declares a `css-select` range other
  than `^6`, when the override is removed or revised, then
  `docs-site/package.json` no longer carries the `svgo@4.1.0`
  `css-select` override (or carries a revision whose reason is recorded in the pull
  request).
- [ ] Given the revised manifest, when the lock is re-written, then
  `npm ls domutils` inside `docs-site/` lists only `domutils` `>=4.1.0`,
  and `npm ls css-what` only `css-what` `>=8.1.0`, with nothing marked
  `invalid`, `missing` or, once the whole override is gone, `overridden`
  beneath `svgo`.
- [ ] Given the revised lock, when `mise run docs:audit:check` runs, then
  it exits 0 with `docs-site/audit-ignores.toml` still `ignore = []`.
- [ ] Given the revised lock, when `mise run docs:build` runs, then its
  `docs-site/dist` is byte-identical (`diff -rq`) to the build before the
  change, or every difference is explained in the pull request.

## Open Questions

- Will the next `svgo` release that moves `css-select` be a 4.x minor or
  a new major? A major would make this a dependency upgrade of `svgo`
  itself rather than a pure override deletion.

## Dependencies

- Blocked by: a released `svgo` declaring a `css-select` range other than
  `^6` (none exists on 2026-12-22, where `svgo@4.1.0` is `latest`).
- Blocks: nothing.

## Assumptions

- `svgo` stays a transitive dependency of the docs site that the build
  does not exercise; if an `svgOptimizer` is ever configured, the removal
  also needs an `svgo` output check like PP-1060's.

## Technical Notes

- Write the lock with the npm the repository pins (PP-1055) if it has
  landed, otherwise with npm 11 as PP-1060 did, so the lock keeps its
  `libc` fields.
- PP-1060's plan
  (`meta/plans/2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories.md`)
  holds throwaway lock and manifest comparison checks that can be reused.

## Drafting Notes

- Kind `task` and priority `low`: the override is working and the gate is
  green; this is upkeep with an external trigger, not a defect.
- "Revisit" covers a new `svgo` range that still resolves a `domutils`
  below 4.1.0, where deleting the override would bring the advisories
  back.

## References

- Source: `meta/work/PP-1060-the-domutils-and-es-toolkit-advisories-fail-the-docs-audit.md`
- Plan: `meta/plans/2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories.md`
- Related: PP-1060, PP-1053, PP-1055
