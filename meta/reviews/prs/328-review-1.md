---
type: "pr-review"
id: "328-review-1"
title: "[PP-1060] Move domutils and es-toolkit to patched releases to clear the docs audit"
date: "2026-12-22T22:27:33+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:328"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "compatibility", "security", "safety", "documentation", "standards"]
review_number: 1
pr_number: 328
tags: []
last_updated: "2026-12-22T22:27:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #328 - [PP-1060] Move domutils and es-toolkit to patched releases to clear the docs audit

**Verdict:** COMMENT

The product change is sound. The nested `svgo` override and the lock move the only installed `domutils` (4.1.2) and `es-toolkit` (1.54.0) above the patched floors of all three high advisories, with no audit ignore. The resolved tree is coherent: every declared range is satisfied, and the new majors are reached only beneath `svgo → css-select@7.0.0`. svgo's adapter covers css-select 7's API. No finding blocks merging. The comments are about how long the override lives (it has no automatic expiry), about a few contradictions in the meta documents, and about one artefact that still has its draft ID.

### Cross-Cutting Themes

- **The override has no expiry signal** (flagged by: compatibility, safety, documentation): the nested `css-select ^7` override applies to any svgo `^4.1.0`, nothing fails when svgo's declared range moves, and nothing in `docs-site/` points to PP-1061. Its retirement depends on someone remembering it, while the repo's other expiring workaround (`audit-ignores.toml`) enforces a `review-by` date.

### Strengths

- ✅ No advisory is suppressed: `audit-ignores.toml` stays `ignore = []`, and the high/critical gate in `tasks/shared/npm_audit.py` is unchanged.
- ✅ The nested override keeps the tree coherent. css-select@7.0.0's declared ranges (`domutils ^4.0.2`, `domhandler ^6.0.1`, `boolbase ^2`, `css-what ^8`, `nth-check ^3`) are all met, and nested copies leave the top-level `boolbase@1`, `css-what@7` and `nth-check@2.1.1` in place for svgo and hast-util-select. No other package depends on the moved `domhandler`/`domelementtype`/`dom-serializer`.
- ✅ The nested `entities@4.5.0` was removed safely: `dom-serializer@3.2.0` and `parse5` both declare `entities ^9.0.0`, which the top-level 9.0.0 satisfies.
- ✅ The API is compatible past svgo's declared range. svgo calls only `selectAll`/`selectOne`/`is` with its own adapter, and that adapter covers every member css-select 7 requires. svgo's own css-what AST never reaches css-select.
- ✅ The `engines.node >=20.19.0` floor is already covered by astro's `>=22.23.4` and the mise-pinned Node 22.23.4, so the ESM-only chain loads through `require(esm)`.
- ✅ The supply-chain footprint is narrow. Every added or moved entry resolves from registry.npmjs.org with sha512 integrity, none has an install script, and the css-select chain comes from the same maintainer as before.
- ✅ The verification is strong: a byte-identical built site against a control build, an `inlineStyles` positive control, an instrumented count of `optimize()` calls, and clear pre- and post-merge steps.
- ✅ The meta artefacts follow the PP-1053 set's frontmatter and filename conventions, and the D1 rationale is consistent across the work item, plan and PR description.

### General Findings

- 🔵 **Security**: npm audit still reports three moderate `css-what` advisories against the top-level `css-what@7.0.0`, which svgo and hast-util-select use directly. They predate this PR and sit below the gate. Consider re-checking `npm audit` when PP-1061 removes the override, because svgo moving to css-what 8 should clear them.
- 🔵 **Safety**: Rollback is gated by the audit. Reverting `docs-site/` would bring back three highs and fail `docs:audit:check` everywhere, so recovering from any css-select 7 problem means rolling forward (adjusting the override), not reverting.
- 🔵 **Safety**: The PP-1060 sync baseline was recorded before the "Close PP-1060" and "Tick PP-1060's criteria" edits, so Linear will show stale status and criteria until the next sync. Run a sync after merging.

## Inline Comments

### `docs-site/package.json:27-30` — Nested override forces css-select ^7 under any svgo ^4.1.0, with nothing to flag when it goes stale
**Severity**: minor | **Confidence**: medium | **Lens**: compatibility + safety

🔵 **Compatibility**

The override applies to any `svgo` matching `^4.1.0`, not just to 4.1.0, which declares `css-select ^6.0.0`. If a later svgo 4.x declares `css-select ^8` or depends on a newer css-select API, npm still forces `^7.0.0` beneath it. `npm ls` then labels it `overridden`, not `invalid`, so nothing reports the mismatch.

🔵 **Safety**

PP-1061 relies on someone remembering a periodic `npm view svgo dependencies`, and nothing in the gate fails when svgo's declared range moves. Today that is harmless, because the docs build never calls svgo's `optimize()`. But if an `svgOptimizer` is ever configured, a drifted tree would first show up as a runtime break or a change in SVG output.

**Suggestion**: Make the expiry automatic. For example, add a cheap check in the docs audit lane that fails or warns once the installed svgo's declared `css-select` range is no longer `^6.0.0`, so PP-1061 triggers itself. Another option is to scope the child override to the exact version it was written for (`"svgo@4.1.0": { "css-select": "^7.0.0" }`), after first checking how npm resolves that key alongside the flat `svgo` range.

---

### `docs-site/package.json:27-30` — The nested override has no visible pointer to why it exists or when it can go
**Severity**: minor | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

The override is a temporary workaround, but JSON cannot hold a comment, and nothing under `docs-site/` or in `tasks/README.md` links it to PP-1061 or to the D1 rationale. The repo's other expiring workaround, `docs-site/audit-ignores.toml`, enforces itself through a mandatory `review-by` date.

**Impact**: A maintainer editing docs-site dependencies finds a nested override with no explanation. They could widen it, copy it or delete it without knowing that PP-1061 sets out when removal is safe without bringing the domutils advisories back.

**Suggestion**: Put a short note where a docs-site maintainer will look, such as a docs-site dependencies note listing each `overrides` entry with its reason and its removal work item, or give PP-1061 a dated review trigger in the style of audit-ignores.

---

### `meta/prs/328-description.md:117-120` — 'Each changed or added version is reached only beneath svgo' leaves out es-toolkit
**Severity**: minor | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

This bullet says "Each changed or added version is reached only beneath `svgo@4.1.0 → css-select@7.0.0`". The same lock change moves `es-toolkit` 1.49.0 → 1.54.0, and the description's own `npm ls` tree shows it is reached through `rehype-mermaid → mermaid-isomorphic → mermaid`. The PP-1060 acceptance criterion and the plan ("other than `es-toolkit`") scope it correctly.

**Suggestion**: Start the sentence with "Apart from `es-toolkit`, …", then regenerate the GitHub PR body from this file.

---

### `meta/prs/328-description.md:91-93` — 'Removing the override later is a pure deletion' overstates what PP-1061 records
**Severity**: minor | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

The PR description, PP-1060 (Upstream dependency and Drafting Notes) and the plan's D1 all say removal will be "a pure deletion" once svgo declares `css-select ^7`. PP-1061, the item that will do the removal, triggers on "any range other than `^6`". Its open questions also note that a new svgo major would make removal "a dependency upgrade of `svgo` itself rather than a pure override deletion", and its requirements allow the override to be kept, narrowed or replaced.

**Suggestion**: Qualify the claim, for example "a pure deletion if the svgo that moves to css-select 7 is a 4.x release (see PP-1061)", and use PP-1061's "any range other than `^6`" as the trigger wording throughout.

---

### `meta/work/PP-1060-the-domutils-and-es-toolkit-advisories-fail-the-docs-audit.md:294-296` — Closed PP-1060 never names its follow-up, PP-1061
**Severity**: minor | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

PP-1060 is now `status: "done"`, but this paragraph still says the removal is "captured as a new work item … with its ID recorded in the pull request description". Its `relates_to` (`["work-item:PP-1053", "work-item:PP-1055", "work-item:PP-1027"]`) leaves out `work-item:PP-1061`, and `last_updated` (21:42:34) is older than the PP-1061 capture and the closing commits.

**Impact**: Someone who reaches the override through PP-1060, the likeliest route from a blame or a Linear search, cannot see that a follow-up exists. The PR description stops being read once the PR merges.

**Suggestion**: Name PP-1061 here, add `work-item:PP-1061` to `relates_to`, and bump `last_updated`.

---

### `meta/work/PP-1061-remove-the-svgo-css-select-override-once-svgo-moves-to-css.md:56-58` — 'Dependabot does not raise pull requests for a transitive package' is too broad
**Severity**: minor | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

Dependabot *security* updates do target transitive dependencies. This PR's own merge notes expect a possible Dependabot security PR for the transitive `es-toolkit`. PP-1060 states it precisely: "Dependabot raises no version updates for a transitive `svgo`".

**Suggestion**: Narrow the sentence to version updates, for example "Dependabot raises no version-update pull requests for a transitive package such as `svgo`'s `css-select`, so nothing will prompt for this removal".

---

### `meta/reviews/work/draft-84tk92-the-domutils-and-es-toolkit-advisories-fail-the-docs-audit-review-1.md:3` — The work-item review keeps the pre-promotion draft ID in its filename and id
**Severity**: minor | **Confidence**: high | **Lens**: standards

🔵 **Standards**

This review's filename and `id` still use the draft key (`draft-84tk92-…-review-1`), although its `target` (`work-item:PP-1060`) and `work_item_id` (`PP-1060`) name the promoted item. It is the only `draft-*` file in `meta/reviews/work/`. Promoted items such as PP-1053 (alias `draft-7ddmge`) have `PP-1053-the-parse5-advisory-fails-the-docs-audit-review-1.md`.

**Impact**: Listing `meta/reviews/work/PP-1060-*` does not find this review, and its `id` breaks the PP-keyed convention.

**Suggestion**: Rename it to `meta/reviews/work/PP-1060-the-domutils-and-es-toolkit-advisories-fail-the-docs-audit-review-1.md` and update `id` to match.

---

### `.accelerator/state/integrations/linear/last-sync.json:1` — Single-line sync baseline rewritten and re-sorted inside the dependency fix
**Severity**: minor | **Confidence**: medium | **Lens**: safety

🔵 **Safety**

The change to this file adds `PP-1060` and `PP-1061`, and it also re-orders existing keys (on `main`, `PP-1052` came after `PP-999`; here it sits in numeric order). No existing entry changes value. The whole minified line is still rewritten, so any other branch that syncs, such as the PP-1027 branch the description says to rebase, will hit a whole-file conflict, and taking one side silently drops the other side's entries. Because the file ships with the dependency fix, a whole-PR revert would also delete the PP-1060/PP-1061 baselines.

**Suggestion**: When this file conflicts, regenerate it by re-running the sync rather than picking a side. If the dependency fix ever has to be rolled back, revert only `docs-site/`. Consider landing sync-state updates in their own commits or PRs.

---

## Per-Lens Results

### Correctness

**Summary**: The resolved tree is coherent. Every declared range is met, the nested boolbase/css-what/nth-check copies leave the top-level copies for svgo and hast-util-select, and the removed nested entities@4.5.0 is covered by the top-level 9.0.0. The PR's factual claims about the lock and the build were confirmed.

**Strengths**: The nested override avoids the incoherent tree a standalone domutils override would create. The new top-level versions are reached only beneath svgo's css-select. es-toolkit 1.54.0 sits within mermaid's `^1.45.1`. svgo's adapter covers css-select 7's needs. Astro imports svgo only inside `svgoOptimizer()`, and none is configured. require(esm) is supported on Node 22.23.4.

**Comments**: One comment, *dropped on verification*: "The advisory floor domutils >=4.1.0 is guaranteed only by the lock" (docs-site/package.json:29, suggestion, low). The CI `docs:audit:check` gate already enforces that floor, and the PR's after-merge notes already require every recreated Dependabot lock to resolve `domutils >=4.1.0`. Its "narrowing" scenario would raise the floor, not lower it, so the comment asked for nothing the PR lacks.

**General Findings**: None.

### Compatibility

**Summary**: The change is sound. svgo uses only `selectAll`/`selectOne`/`is` with its own adapter, the Node floor is already covered, and es-toolkit is a minor bump within range. The remaining risk is that the override is not tied to a specific svgo version.

**Strengths**: The adapter covers css-select 7's `Adapter` interface. svgo's css-what AST never reaches css-select. The engines floor is covered by astro and mise. No other consumer depends on the moved majors. The `"."` override form is supported since npm 8.3.

**Comments**: The override can go stale and force css-select ^7 under a future svgo (package.json:27-30, minor, medium). Merged with the safety lens's comment on the same lines. The agent anchored it to diff.patch line numbers, and it was remapped to the file lines.

**General Findings**: None.

### Security

**Summary**: The advisories are fully cleared, with no ignores. Every changed entry comes from registry.npmjs.org with sha512 integrity, none has an install script, and the publisher footprint is unchanged.

**Strengths**: There is no suppression. There is a single installed copy of each patched package. The graph stays coherent, the scope is tight, and the residual risk is disclosed openly.

**Comments**: None.

**General Findings**: The moderate css-what advisories remain on the top-level copy svgo uses (suggestion).

### Safety

**Summary**: The change is low risk operationally, with a verified minimal blast radius. The concerns are the bundled single-line sync baseline and the override's lack of an automated expiry.

**Strengths**: Zero `optimize()` calls in the build and a byte-identical site. The override is scoped. The Node floor is met. The PP-1061 path is clear. The PR gives explicit merge steps.

**Comments**: The single-line sync baseline is bundled with the dependency fix (last-sync.json:1, minor, medium). Verified: PP-1060 and PP-1061 are added, existing keys are re-sorted and no existing value changes. The nested override has no automated expiry signal (package.json:27-30, minor, medium), merged with compatibility.

**General Findings**: Rollback is gated by the audit (suggestion). The PP-1060 baseline was recorded before later work-item edits (suggestion; verified from the commit order).

### Documentation

**Summary**: The PR is very well documented, and the versions match the lock. The risks are the override's discoverability, the closed PP-1060 not naming PP-1061, and small contradictions between documents.

**Strengths**: The lock table matches the diff. The D1 rationale is consistent. PP-1061 has concrete triggers and criteria. The merge steps are clear.

**Comments**: Five comments, all verified and posted (the es-toolkit scope claim, the override pointer, PP-1060 not naming PP-1061, "pure deletion" versus PP-1061, and the overbroad Dependabot claim). The agent's line anchors were diff.patch line numbers and were remapped to file lines.

**General Findings**: None.

### Standards

**Summary**: The product change and almost all the meta artefacts follow the conventions. The one exception is that the work-item review keeps its draft ID.

**Strengths**: The override shape matches the existing nested overrides. The frontmatter matches the PP-1053 set. The promoted work items follow the convention, and the filenames follow established patterns.

**Comments**: The work-item review keeps its pre-promotion draft ID (draft-84tk92-…-review-1.md:3, minor, high). Verified: it is the only `draft-*` file in meta/reviews/work/.

**General Findings**: None.

---
*Review generated by /accelerator:review-pr*

**Posted**: https://github.com/atomicinnovation/accelerator/pull/328#pullrequestreview-6469636409
