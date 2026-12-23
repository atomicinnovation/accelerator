---
type: "codebase-research"
id: "2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories"
title: "Resolving the domutils and es-toolkit advisories in the docs-site dependency tree"
date: "2026-12-22T21:38:31+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1060"
parent: "work-item:PP-1060"
relates_to: ["codebase-research:2026-12-22-PP-1053-resolving-the-parse5-advisory"]
topic: "Resolving the domutils and es-toolkit advisories in the docs-site dependency tree"
tags: ["research", "codebase", "docs-site", "npm", "audit", "advisories", "domutils", "es-toolkit", "svgo", "css-select", "mermaid"]
revision: "25bb8d49aa8d8ab871cba5146e313d16c1c5107f"
repository: "accelerator"
last_updated: "2026-12-22T21:38:31+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Resolving the domutils and es-toolkit advisories in the docs-site dependency tree

**Date**: 2026-12-22T21:38:31+00:00
**Author**: Toby Clemson
**Git Commit**: 25bb8d49aa8d8ab871cba5146e313d16c1c5107f
**Branch**: none (jj workspace `docs-advisories`, descending from `main` /
`main@origin` at `ab1bde243c2010f0df032aa54b1d49dd4195cee2`)
**Repository**: accelerator

## Research Question

For PP-1060 (the domutils and es-toolkit advisories fail the docs
audit): exactly how to resolve GHSA-mc5p-3gj7-h877 (`es-toolkit`, by a
lock-only update) and GHSA-42h4-gpjh-8xhf (`domutils`, by a
`"domutils": "^4.1.0"` override, with the `css-select ^7` fallback under
`svgo`) in `docs-site`, and whether each path keeps the docs build and the
built site identical to `main`'s.

## Summary

**Both fixes work at runtime, and the built site is byte-identical to
`main`'s on every path.** The `es-toolkit` update and both `domutils`
paths, applied separately or together:

- build all 120 pages, with link validation passing;
- install with the pinned Node 22.23.4 / npm 10.9.9 `npm ci` and leave the
  lock byte-identical;
- leave `npm ls domutils es-toolkit` exiting 0;
- give svgo `optimize()` output byte-identical to `main`'s;
- produce a `dist/` tree that `diff -rq` finds byte-identical to `main`'s
  build.

With both changes in, the gate passes; with either one alone, it still
fails on the other advisory.

**But the preferred `domutils` override fails the work item's lock-diff
criterion, because the item predicted the lock wrongly.** It assumed the
top-level `dom-serializer@2.0.0` stays "for its other dependents". It has
none: `domutils@3.2.2` is its only dependent. With the override, npm
therefore:

- moves the top-level `dom-serializer` 2.0.0 → 3.2.0;
- removes `dom-serializer/node_modules/entities@4.5.0`, since
  `dom-serializer@3` uses the top-level `entities@9.0.0`;
- nests `domhandler@6.0.1` and `domelementtype@3.0.0` under
  `dom-serializer` as well as under `domutils`;
- nests no `dom-serializer` under `domutils`.

Every one of these entries is reached only through `domutils`. But the
criterion lists exactly `es-toolkit`, `domutils` and
`domutils/node_modules/{domhandler,dom-serializer,domelementtype}`, and it
requires the top-level `dom-serializer` to stay unchanged. No npm run can
give that shape, because npm prunes an orphaned `dom-serializer@2.0.0`.

**Taken literally, the work item's rule therefore sends the fix to the
fallback**, and the fallback passes every check, its lock-diff criterion
included. The alternative is to amend the preferred path's lock criterion
to "`es-toolkit`, `domutils`, and packages reached only through
`domutils`", mirroring the fallback's wording. That is a decision for the
user (see Open Questions).

**Neither package is ever executed by the docs build.** These two facts
are what make the site identical:

- **svgo never runs.** `docs-site/astro.config.mjs` sets no
  `svgOptimizer`, and an instrumented build made 0 `optimize()` calls and
  loaded no `svgo`, `css-select` or `domutils` module.
- **The installed `es-toolkit` is never loaded.** Mermaid diagrams are
  rendered in Chromium from `mermaid/dist/mermaid.js`, a self-contained
  bundle carrying its own inlined `es-toolkit@1.45.1`.

**A third high advisory has appeared since the item was written.**
GHSA-67qx-9g9r-35qr (`domutils >=2.8.0 <=4.0.2`, "Nested feed items
multiply media objects in getFeed()") now blocks the gate on `main` too.
Both `domutils` paths install 4.1.2, which clears it.

## Detailed Findings

### The audit on `main` today

The gate's own `parse_report` / `blocking_advisories` /
`lapsed_ignores` (`tasks/shared/npm_audit.py:38-96`), run over
`npm audit --json` on `main`'s tree with the empty
`docs-site/audit-ignores.toml` and dated 2026-12-22, block on **three**
advisories:

- GHSA-42h4-gpjh-8xhf `domutils` (high, `>=1.3.0 <=4.0.2`);
- GHSA-67qx-9g9r-35qr `domutils` (high, `>=2.8.0 <=4.0.2`). This one is
  new since the work item was written; its title is "Nested feed items
  multiply media objects in getFeed()";
- GHSA-mc5p-3gj7-h877 `es-toolkit` (high, `>=1.26.0 <1.53.1`).

npm's totals are 14 vulnerabilities: 3 low, 8 moderate and 3 high. The
moderate advisories that do not block are:

- `domutils`: GHSA-qx47-vpjg-465w, GHSA-f3vc-4w2g-4762,
  GHSA-5pwf-qwq7-cwxj and GHSA-pvqx-4ghw-x6gp;
- `css-what@7.0.0`: GHSA-4x64-245j-54h4, GHSA-2xp8-p559-r942 and
  GHSA-9j36-46c5-8qff;
- `katex`, low: GHSA-238p-pmpm-9mq7, via `mermaid`.

### Method (throwaway copies only)

**The template copy.**

- Under the scratchpad, I made one template root holding copies of
  `docs-site/` (without `node_modules`, `dist`, `.astro` or generated
  pages), `.claude-plugin/`, `skills/`, `assets/` and
  `cli/visualiser/frontend/public/fonts/`. The symlinks in `docs-site`
  point into those directories.
- The workspace differs from `main` only under `meta/`, and its
  `docs-site/package.json` and `package-lock.json` are byte-identical to
  `main`'s.

**The generated pages.**

- `tasks/shared/{skill_pages,files,paths}.py` were copied into the
  scratchpad. `generate_pages(<template>)` was run with the pinned Python
  3.14.4 and `pyyaml==6.0.3`.
- It gave 85 skill pages plus the index, as in PP-1053.
- The workspace's `.venv` is empty, so `invoke` was not used.

**The seven trees.** The template was copied into seven trees:

| Tree | Change |
|---|---|
| `base1`, `base2` | none (`main`, twice) |
| `es` | `es-toolkit` lock-only update |
| `dom` | `domutils` override only |
| `both` | `es-toolkit` update, then the `domutils` override |
| `fb` | `css-select` fallback only |
| `fbboth` | `es-toolkit` update, then the fallback |

**The steps run in each tree.**

- Each lock was written inside the tree's `docs-site/` with
  `npx -y npm@11.21.3` (PP-1055 has not landed).
- Each tree was then installed with the pinned toolchain (`npm ci`, with
  `PATH` set to the mise-installed Node 22.23.4, which bundles npm 10.9.9)
  and built with `npm run build`.
- The `docs-site/` installed under the workspace was not touched.
- `lastUpdated` cannot read VCS timestamps in these copies, which have
  no VCS. That holds identically for every tree, so it cannot cause a
  difference.

### es-toolkit: the lock-only update

`npx -y npm@11.21.3 update --package-lock-only es-toolkit` leaves
`package.json` byte-identical. In the lock it changes only the
`node_modules/es-toolkit` entry (`docs-site/package-lock.json:4156` on
`main`), a 10-line change (+6 −4):

```diff
     "node_modules/es-toolkit": {
-      "version": "1.49.0",
-      "resolved": "https://registry.npmjs.org/es-toolkit/-/es-toolkit-1.49.0.tgz",
-      "integrity": "sha512-G5iZ6Pc/FNRY/soKZHC+TxGDD83rHUDXxzaWhGCX44vAv/tMs56WMusnm/KMNK+luUPsgA9U28cGr4RDlSzL2g==",
+      "version": "1.54.0",
+      "resolved": "https://registry.npmjs.org/es-toolkit/-/es-toolkit-1.54.0.tgz",
+      "integrity": "sha512-FJGi3boRWj37yPXkjLxSJnz0NZoDrBZbmWFz1EBu4bi57oeiOubUrucPwm4TEF4z5G4RIfD28utqMrXa/evTNQ==",
       "license": "MIT",
       "workspaces": [
         "docs",
-        "benchmarks"
+        "benchmarks",
+        "tests/types",
+        "tests/browser-compat"
       ]
     },
```

- **The diff.**
  - The `workspaces` field is es-toolkit's own published metadata, which
    npm copies into the lock. No other entry, top-level key or `libc`
    field changes.
  - The result is identical whether the update runs before or after the
    `domutils` change: the `both` and `fbboth` locks are each exactly
    the union of the separate diffs.
- **The version.** 1.54.0 is `latest` and within mermaid 11.17.2's
  `^1.45.1`. It was published 2026-12-11 by toss-build-bot, raon0211 and
  toss-public, so it is more than a week old.
- **`npm ls es-toolkit`** shows only `es-toolkit@1.54.0` under
  `mermaid@11.17.2` and exits 0.
- **Why it cannot change the site.**
  - `rehype-mermaid` with `strategy: 'img-svg'`
    (`docs-site/astro.config.mjs:22`) renders through `mermaid-isomorphic`.
  - That package loads
    `import.meta.resolve('mermaid/dist/mermaid.js')` into Playwright's
    Chromium (`node_modules/mermaid-isomorphic/dist/mermaid-isomorphic.js:134`).
  - `mermaid.js` is an IIFE bundle that inlines its own copy of
    `es-toolkit@1.45.1`; the paths in its comments are
    `.pnpm/es-toolkit@1.45.1/...`. It does not include `es-toolkit`'s
    `compat/template`.
  - Only `mermaid.core.mjs` and its chunks import `es-toolkit/compat`
    externally, and nothing in the build imports them. A module-load hook
    (see the svgo section) saw no `mermaid` or `es-toolkit` module loaded
    by Node during the build.

### domutils: the preferred `"domutils": "^4.1.0"` override

`package.json` diff (the entry placed next to `svgo`, the only override it
relates to; `docs-site/package.json:27` on `main`):

```diff
     "devalue": "^5.9.3",
     "svgo": "^4.1.0",
+    "domutils": "^4.1.0",
     "js-yaml": "^4.3.2",
```

`npx -y npm@11.21.3 install --package-lock-only` then produces this lock
diff. Here it is combined with `es-toolkit`: 106 changed lines (+83 −23).

| Entry | Change |
|---|---|
| `node_modules/domutils` | 3.2.2 → 4.1.2 |
| `node_modules/domutils/node_modules/domhandler` | added, 6.0.1 |
| `node_modules/domutils/node_modules/domelementtype` | added, 3.0.0 |
| `node_modules/dom-serializer` | **2.0.0 → 3.2.0 (top level)** |
| `node_modules/dom-serializer/node_modules/domhandler` | **added, 6.0.1** |
| `node_modules/dom-serializer/node_modules/domelementtype` | **added, 3.0.0** |
| `node_modules/dom-serializer/node_modules/entities` | **removed (was 4.5.0)** |
| `node_modules/es-toolkit` | 1.49.0 → 1.54.0 |

```diff
@@ -4039,29 +4039,52 @@
       }
     },
     "node_modules/dom-serializer": {
-      "version": "2.0.0",
-      "resolved": "https://registry.npmjs.org/dom-serializer/-/dom-serializer-2.0.0.tgz",
-      "integrity": "sha512-wIkAryiqt/nV5EQKqQpo3SToSOV9J0DnbJqwK7Wv/Trc92zIAYZ4FlMu+JPFW1DfGFt81ZTCGgDEabffXeLyJg==",
+      "version": "3.2.0",
+      "resolved": "https://registry.npmjs.org/dom-serializer/-/dom-serializer-3.2.0.tgz",
+      "integrity": "sha512-qSwy2wBIDAEcElArdIvo2TIarfWJuyKrtmNFPQ43l3ADeEdvXxTcmjFKb+Xw+1ryolATMQLCsecVnypTnFeHKg==",
       "license": "MIT",
       "dependencies": {
-        "domelementtype": "^2.3.0",
-        "domhandler": "^5.0.2",
-        "entities": "^4.2.0"
+        "domelementtype": "^3.0.0",
+        "domhandler": "^6.0.0",
+        "entities": "^9.0.0"
+      },
+      "engines": {
+        "node": ">=20.19.0"
       },
       "funding": {
+        "type": "github",
         "url": "https://github.com/cheeriojs/dom-serializer?sponsor=1"
       }
     },
-    "node_modules/dom-serializer/node_modules/entities": {
-      "version": "4.5.0",
-      "resolved": "https://registry.npmjs.org/entities/-/entities-4.5.0.tgz",
-      "integrity": "sha512-V0hjH4dGPh9Ao5p0MoRY6BVqtwCjhz6vI5LT8AJ55H+4g9/4vbHx1I54fS0XuclLhDHArPQCiMjDxjaL8fPxhw==",
+    "node_modules/dom-serializer/node_modules/domelementtype": {
+      "version": "3.0.0",
+      "resolved": "https://registry.npmjs.org/domelementtype/-/domelementtype-3.0.0.tgz",
+      "integrity": "sha512-umCQid3jKbDmVjx8jGaW7uUykm4DEUeyV21hPxNMo2nV955DhUThwqyOIDtreepP31hl84X7G5U9ZfsWvIB3Pg==",
+      "funding": [
+        {
+          "type": "github",
+          "url": "https://github.com/sponsors/fb55"
+        }
+      ],
       "license": "BSD-2-Clause",
       "engines": {
-        "node": ">=0.12"
+        "node": ">=20.19.0"
+      }
+    },
+    "node_modules/dom-serializer/node_modules/domhandler": {
+      "version": "6.0.1",
+      "resolved": "https://registry.npmjs.org/domhandler/-/domhandler-6.0.1.tgz",
+      "integrity": "sha512-gYzvtM72ZtxQO0T048kd6HWSbbGCNOUwcnfQ01cqIJ4X2IYKFFHZ5mKvrQETcFXxsRObZulDaKmy//R7TPtsBg==",
+      "license": "BSD-2-Clause",
+      "dependencies": {
+        "domelementtype": "^3.0.0"
       },
+      "engines": {
+        "node": ">=20.19.0"
+      },
       "funding": {
-        "url": "https://github.com/fb55/entities?sponsor=1"
+        "type": "github",
+        "url": "https://github.com/fb55/domhandler?sponsor=1"
       }
     },
     "node_modules/domelementtype": {
@@ -4101,17 +4124,52 @@
       }
     },
     "node_modules/domutils": {
-      "version": "3.2.2",
-      "resolved": "https://registry.npmjs.org/domutils/-/domutils-3.2.2.tgz",
-      "integrity": "sha512-6kZKyUajlDuqlHKVX1w7gyslj9MPIXzIFiz/rGu35uC1wMi+kMhQwGhl4lt9unC9Vb9INnY9Z3/ZA3+FhASLaw==",
-      "license": "BSD-2-Clause",
+      "version": "4.1.2",
+      "resolved": "https://registry.npmjs.org/domutils/-/domutils-4.1.2.tgz",
+      "integrity": "sha512-oSgrKh9KaGyxAsJSThQksmgAExC1H+pns6jiR63KYshmOIO96L5mt77RwcjsVT9SyRH/AyjLOVqORK49HQ+XAg==",
+      "license": "BSD-2-Clause",
       "dependencies": {
-        "dom-serializer": "^2.0.0",
-        "domelementtype": "^2.3.0",
-        "domhandler": "^5.0.3"
+        "dom-serializer": "^3.2.0",
+        "domelementtype": "^3.0.0",
+        "domhandler": "^6.0.0"
       },
+      "engines": {
+        "node": ">=20.19.0"
+      },
       "funding": {
+        "type": "github",
         "url": "https://github.com/fb55/domutils?sponsor=1"
+      }
+    },
+    "node_modules/domutils/node_modules/domelementtype": {
+      "version": "3.0.0",
+      "resolved": "https://registry.npmjs.org/domelementtype/-/domelementtype-3.0.0.tgz",
+      "integrity": "sha512-umCQid3jKbDmVjx8jGaW7uUykm4DEUeyV21hPxNMo2nV955DhUThwqyOIDtreepP31hl84X7G5U9ZfsWvIB3Pg==",
+      "funding": [
+        {
+          "type": "github",
+          "url": "https://github.com/sponsors/fb55"
+        }
+      ],
+      "license": "BSD-2-Clause",
+      "engines": {
+        "node": ">=20.19.0"
+      }
+    },
+    "node_modules/domutils/node_modules/domhandler": {
+      "version": "6.0.1",
+      "resolved": "https://registry.npmjs.org/domhandler/-/domhandler-6.0.1.tgz",
+      "integrity": "sha512-gYzvtM72ZtxQO0T048kd6HWSbbGCNOUwcnfQ01cqIJ4X2IYKFFHZ5mKvrQETcFXxsRObZulDaKmy//R7TPtsBg==",
+      "license": "BSD-2-Clause",
+      "dependencies": {
+        "domelementtype": "^3.0.0"
+      },
+      "engines": {
+        "node": ">=20.19.0"
+      },
+      "funding": {
+        "type": "github",
+        "url": "https://github.com/fb55/domhandler?sponsor=1"
       }
     },
     "node_modules/dset": {
```

(The `es-toolkit` hunk shown above completes this diff. The
`"license": "BSD-2-Clause"` line in the `domutils` hunk is diff alignment,
not a change.)

- **Why the shape differs from the item's prediction.** On `main`, the
  lock's dependents of each package in this chain are:

  | Package | Dependents on `main` |
  |---|---|
  | `dom-serializer@2.0.0` | `domutils@3.2.2` only |
  | `domhandler@5.0.3` | `css-select@6.0.0`, `dom-serializer@2.0.0`, `domutils@3.2.2` |
  | `domelementtype@2.3.0` | `domhandler`, `dom-serializer`, `domutils` |

  Once `domutils` moves, `dom-serializer@2.0.0` is orphaned, so npm
  replaces it at the top level with 3.2.0. `domhandler@5` and
  `domelementtype@2` stay at the top level for `css-select@6`, so
  `domutils@4` and `dom-serializer@3` each get their own nested v6/v3.
- **What is reached through what.** In the fix's tree,
  `npm ls dom-serializer domhandler domelementtype` shows every changed or
  added entry under `svgo → css-select@6.0.0 → domutils@4.1.2 overridden`.
  In `main`'s tree, `npm ls entities` shows the removed `entities@4.5.0`
  only under `dom-serializer@2.0.0`.
- **What the criterion allows.** The changes are confined to `domutils`
  and what only it reaches, but the item's lock-diff criterion does not
  allow them: it names the top-level `dom-serializer` as unchanged and
  expects `dom-serializer` nested under `domutils`.
- **`npm ls domutils`** exits 0 and lists one entry,
  `domutils@4.1.2 overridden`, under `svgo@4.1.0 → css-select@6.0.0`. No
  entry is marked `invalid` or `missing`.
- **Versions.** All were published 2026-12-04 or earlier by fb55, so all
  are more than a week old:

  | Package | Published |
  |---|---|
  | `domutils` 4.1.2 | 2026-12-04 |
  | `dom-serializer` 3.2.0 | 2026-12-03 |
  | `domhandler` 6.0.1 | 2026-03-17 |
  | `domelementtype` 3.0.0 | 2026-03-17 |

### domutils: the fallback, `css-select ^7` under `svgo`

`package.json` diff (`docs-site/package.json:27` on `main`):

```diff
     "devalue": "^5.9.3",
-    "svgo": "^4.1.0",
+    "svgo": {
+      ".": "^4.1.0",
+      "css-select": "^7.0.0"
+    },
     "js-yaml": "^4.3.2",
```

`npx -y npm@11.21.3 install --package-lock-only` then produces this lock
diff. Here it is combined with `es-toolkit`: 136 changed lines (+92 −44).
`svgo` stays 4.1.0.

| Entry | Change |
|---|---|
| `node_modules/css-select` | 6.0.0 → 7.0.0 |
| `node_modules/css-select/node_modules/boolbase` | added, 2.0.0 |
| `node_modules/css-select/node_modules/css-what` | added, 8.1.0 |
| `node_modules/css-select/node_modules/nth-check` | added, 3.0.1 |
| `node_modules/domutils` | 3.2.2 → 4.1.2 |
| `node_modules/dom-serializer` | 2.0.0 → 3.2.0 |
| `node_modules/dom-serializer/node_modules/entities` | removed (was 4.5.0) |
| `node_modules/domhandler` | 5.0.3 → 6.0.1 |
| `node_modules/domelementtype` | 2.3.0 → 3.0.0 |
| `node_modules/es-toolkit` | 1.49.0 → 1.54.0 |

```diff
@@ -3325,21 +3325,67 @@
       }
     },
     "node_modules/css-select": {
-      "version": "6.0.0",
-      "resolved": "https://registry.npmjs.org/css-select/-/css-select-6.0.0.tgz",
-      "integrity": "sha512-rZZVSLle8v0+EY8QAkDWrKhpgt6SA5OtHsgBnsj6ZaLb5dmDVOWUDtQitd9ydxxvEjhewNudS6eTVU7uOyzvXw==",
+      "version": "7.0.0",
+      "resolved": "https://registry.npmjs.org/css-select/-/css-select-7.0.0.tgz",
+      "integrity": "sha512-snmjEVXy+1LnwXdxhYvTMj1d9tOh4HxkA1YmoayVBeeyR2C14Pum7fcxJIm4SswYspVy866eYNwlH6xC3/VH5g==",
       "license": "BSD-2-Clause",
       "dependencies": {
-        "boolbase": "^1.0.0",
-        "css-what": "^7.0.0",
-        "domhandler": "^5.0.3",
-        "domutils": "^3.2.2",
-        "nth-check": "^2.1.1"
+        "boolbase": "^2.0.0",
+        "css-what": "^8.0.0",
+        "domhandler": "^6.0.1",
+        "domutils": "^4.0.2",
+        "nth-check": "^3.0.1"
+      },
+      "engines": {
+        "node": ">=20.19.0"
       },
       "funding": {
+        "type": "github",
         "url": "https://github.com/sponsors/fb55"
       }
     },
+    "node_modules/css-select/node_modules/boolbase": {
+      "version": "2.0.0",
+      "resolved": "https://registry.npmjs.org/boolbase/-/boolbase-2.0.0.tgz",
+      "integrity": "sha512-DkVaaQHymRhpYEYo9x1oo7Q7B0Y6KJUsjm3c9eTyFDby4MHLBTwZ6ZDWBel5zrYxj1WsZgC5oLpiz+93MluXeA==",
+      "license": "ISC",
+      "engines": {
+        "node": ">=20.19.0"
+      },
+      "funding": {
+        "type": "github",
+        "url": "https://github.com/sponsors/fb55"
+      }
+    },
+    "node_modules/css-select/node_modules/css-what": {
+      "version": "8.1.0",
+      "resolved": "https://registry.npmjs.org/css-what/-/css-what-8.1.0.tgz",
+      "integrity": "sha512-P7VMq265N8+Qgb8o6dPpyGgq4oPa8kLaLKOadQva5Tk+JwPALXRh9TIqN3U4moxXJIUFrMFbgqg9D54FuWpGgQ==",
+      "license": "BSD-2-Clause",
+      "engines": {
+        "node": ">=20.19.0"
+      },
+      "funding": {
+        "type": "github",
+        "url": "https://github.com/sponsors/fb55"
+      }
+    },
+    "node_modules/css-select/node_modules/nth-check": {
+      "version": "3.0.1",
+      "resolved": "https://registry.npmjs.org/nth-check/-/nth-check-3.0.1.tgz",
+      "integrity": "sha512-GX0gsdbGVCgnRgbeGaubfjpBXyYRWOOCVeYh08bSQvDZqxz5ndXs1OTfAt/h36G1xvI94YIspsI0sVFqAV9+RQ==",
+      "license": "BSD-2-Clause",
+      "dependencies": {
+        "boolbase": "^2.0.0"
+      },
+      "engines": {
+        "node": ">=20.19.0"
+      },
+      "funding": {
+        "type": "github",
+        "url": "https://github.com/fb55/nth-check?sponsor=1"
+      }
+    },
     "node_modules/css-selector-parser": {
       "version": "3.3.0",
       "resolved": "https://registry.npmjs.org/css-selector-parser/-/css-selector-parser-3.3.0.tgz",
@@ -4039,55 +4085,51 @@
       }
     },
     "node_modules/dom-serializer": {
-      "version": "2.0.0",
-      "resolved": "https://registry.npmjs.org/dom-serializer/-/dom-serializer-2.0.0.tgz",
-      "integrity": "sha512-wIkAryiqt/nV5EQKqQpo3SToSOV9J0DnbJqwK7Wv/Trc92zIAYZ4FlMu+JPFW1DfGFt81ZTCGgDEabffXeLyJg==",
+      "version": "3.2.0",
+      "resolved": "https://registry.npmjs.org/dom-serializer/-/dom-serializer-3.2.0.tgz",
+      "integrity": "sha512-qSwy2wBIDAEcElArdIvo2TIarfWJuyKrtmNFPQ43l3ADeEdvXxTcmjFKb+Xw+1ryolATMQLCsecVnypTnFeHKg==",
       "license": "MIT",
       "dependencies": {
-        "domelementtype": "^2.3.0",
-        "domhandler": "^5.0.2",
-        "entities": "^4.2.0"
+        "domelementtype": "^3.0.0",
+        "domhandler": "^6.0.0",
+        "entities": "^9.0.0"
       },
-      "funding": {
-        "url": "https://github.com/cheeriojs/dom-serializer?sponsor=1"
-      }
-    },
-    "node_modules/dom-serializer/node_modules/entities": {
-      "version": "4.5.0",
-      "resolved": "https://registry.npmjs.org/entities/-/entities-4.5.0.tgz",
-      "integrity": "sha512-V0hjH4dGPh9Ao5p0MoRY6BVqtwCjhz6vI5LT8AJ55H+4g9/4vbHx1I54fS0XuclLhDHArPQCiMjDxjaL8fPxhw==",
-      "license": "BSD-2-Clause",
       "engines": {
-        "node": ">=0.12"
+        "node": ">=20.19.0"
       },
       "funding": {
-        "url": "https://github.com/fb55/entities?sponsor=1"
+        "type": "github",
+        "url": "https://github.com/cheeriojs/dom-serializer?sponsor=1"
       }
     },
     "node_modules/domelementtype": {
-      "version": "2.3.0",
-      "resolved": "https://registry.npmjs.org/domelementtype/-/domelementtype-2.3.0.tgz",
-      "integrity": "sha512-OLETBj6w0OsagBwdXnPdN0cnMfF9opN69co+7ZrbfPGrdpPVNBUj02spi6B1N7wChLQiPn4CSH/zJvXw56gmHw==",
+      "version": "3.0.0",
+      "resolved": "https://registry.npmjs.org/domelementtype/-/domelementtype-3.0.0.tgz",
+      "integrity": "sha512-umCQid3jKbDmVjx8jGaW7uUykm4DEUeyV21hPxNMo2nV955DhUThwqyOIDtreepP31hl84X7G5U9ZfsWvIB3Pg==",
       "funding": [
         {
           "type": "github",
           "url": "https://github.com/sponsors/fb55"
         }
       ],
-      "license": "BSD-2-Clause"
+      "license": "BSD-2-Clause",
+      "engines": {
+        "node": ">=20.19.0"
+      }
     },
     "node_modules/domhandler": {
-      "version": "5.0.3",
-      "resolved": "https://registry.npmjs.org/domhandler/-/domhandler-5.0.3.tgz",
-      "integrity": "sha512-cgwlv/1iFQiFnU96XXgROh8xTeetsnJiDsTc7TYCLFd9+/WNkIqPTxiM/8pSd8VIrhXGTf1Ny1q1hquVqDJB5w==",
+      "version": "6.0.1",
+      "resolved": "https://registry.npmjs.org/domhandler/-/domhandler-6.0.1.tgz",
+      "integrity": "sha512-gYzvtM72ZtxQO0T048kd6HWSbbGCNOUwcnfQ01cqIJ4X2IYKFFHZ5mKvrQETcFXxsRObZulDaKmy//R7TPtsBg==",
       "license": "BSD-2-Clause",
       "dependencies": {
-        "domelementtype": "^2.3.0"
+        "domelementtype": "^3.0.0"
       },
       "engines": {
-        "node": ">= 4"
+        "node": ">=20.19.0"
       },
       "funding": {
+        "type": "github",
         "url": "https://github.com/fb55/domhandler?sponsor=1"
       }
     },
@@ -4101,16 +4143,20 @@
       }
     },
     "node_modules/domutils": {
-      "version": "3.2.2",
-      "resolved": "https://registry.npmjs.org/domutils/-/domutils-3.2.2.tgz",
-      "integrity": "sha512-6kZKyUajlDuqlHKVX1w7gyslj9MPIXzIFiz/rGu35uC1wMi+kMhQwGhl4lt9unC9Vb9INnY9Z3/ZA3+FhASLaw==",
+      "version": "4.1.2",
+      "resolved": "https://registry.npmjs.org/domutils/-/domutils-4.1.2.tgz",
+      "integrity": "sha512-oSgrKh9KaGyxAsJSThQksmgAExC1H+pns6jiR63KYshmOIO96L5mt77RwcjsVT9SyRH/AyjLOVqORK49HQ+XAg==",
       "license": "BSD-2-Clause",
       "dependencies": {
-        "dom-serializer": "^2.0.0",
-        "domelementtype": "^2.3.0",
-        "domhandler": "^5.0.3"
+        "dom-serializer": "^3.2.0",
+        "domelementtype": "^3.0.0",
+        "domhandler": "^6.0.0"
       },
+      "engines": {
+        "node": ">=20.19.0"
+      },
       "funding": {
+        "type": "github",
         "url": "https://github.com/fb55/domutils?sponsor=1"
       }
     },
```

(Plus the same `es-toolkit` hunk.)

- **The fallback's lock-diff criterion holds.**
  - In the fix's tree, `npm ls <package> --all` shows every changed or
    added entry only under `svgo@4.1.0 → css-select@7.0.0 overridden`:
    `dom-serializer`, `domelementtype`, `domhandler` and `domutils`, plus
    the nested `boolbase@2.0.0`, `css-what@8.1.0` and `nth-check@3.0.1`.
  - The top-level `boolbase@1.0.0`, `css-what@7.0.0` and `nth-check@2.1.1`
    stay put, for `svgo` itself (`css-what ^7`) and `hast-util-select`
    (`nth-check ^2`).
  - In `main`'s tree, the removed `entities@4.5.0` is reached only through
    `dom-serializer@2.0.0`, under `css-select`.
  - `svgo`, `mermaid`, `mermaid-isomorphic` and every direct dependency
    stay where they were.
- **`npm ls domutils`** exits 0 and shows `domutils@4.1.2` under
  `svgo@4.1.0 overridden → css-select@7.0.0 overridden`.
- **The tree is coherent.** Every package resolves inside its own
  declared ranges except `svgo → css-select`, which is the override
  itself. With the preferred override, by contrast, `css-select@6.0.0`
  (declaring `domutils ^3.2.2` and `domhandler ^5.0.3`) runs against
  `domutils@4`, which expects `domhandler` 6 nodes.
- **It also fixes one more `css-select` advisory chain.** `css-select` no
  longer appears in `npm audit`. `css-what@7.0.0` stays flagged
  (moderate) because `svgo` depends on it directly.
- **Versions.** All by fb55:

  | Package | Published |
  |---|---|
  | `css-select` 7.0.0 | 2026-03-22 |
  | `css-what` 8.1.0 | 2026-12-02 |
  | `nth-check` 3.0.1 | 2026-03-17 |
  | `boolbase` 2.0.0 | 2026-03-17 |

  `npm view svgo` still reports 4.1.0 declaring `css-select ^6.0.0`, so
  there is no upstream release to wait for.

### The audit gate, per tree

Each tree's `npm audit --json` (installed tree, 2026-12-22) was fed
through the gate's own functions with the empty ignore list:

| Tree | Blocking | npm totals (low/mod/high) |
|---|---|---|
| `main` (`base1`) | GHSA-42h4-gpjh-8xhf, GHSA-67qx-9g9r-35qr, GHSA-mc5p-3gj7-h877 | 3 / 8 / 3 |
| `es` only | GHSA-42h4-gpjh-8xhf (and GHSA-67qx's `domutils` entry) | 3 / 8 / 2 |
| `dom` only | GHSA-mc5p-3gj7-h877 | 3 / 9 / 1 |
| `fb` only | GHSA-mc5p-3gj7-h877 | 3 / 8 / 1 |
| `both` (override + es) | **none** | 3 / 9 / 0 |
| `fbboth` (fallback + es) | **none** | 3 / 8 / 0 |

- **No lapsed ignores** were reported in any tree.
- **What remains with the override.** The moderate count rises to 9
  because `css-select@6.0.0` stays flagged moderate through `css-what`.
- **What remains with the fallback.** It leaves the `css-what` chain
  (through `svgo`, `astro` and the Starlight packages) and the `katex`
  chain (low).
- **The `es`-only row.** The audit listed only GHSA-42h4 among the
  blocking advisories. GHSA-67qx also still applies to `domutils@3.2.2`,
  so both domutils highs remain until `domutils` moves.

### npm ci with the pinned toolchain

- **Every tree.** In all seven trees, `npm ci` under Node 22.23.4 /
  npm 10.9.9 exited 0 and left `package-lock.json`'s `shasum` unchanged:
  - 512 packages on `main` and in the `es` tree;
  - 515 with the override;
  - 514 with the fallback.
- **`npm ls --all`** exits 0 in every tree. Its only flags are 9
  pre-existing `extraneous` wasm entries (`@emnapi/*`, `@napi-rs/*`,
  `@tybys/*`, `@img/sharp-wasm32`) and `UNMET OPTIONAL` lines, and they
  are identical on `main`.

### The svgo check

**The SVG.** `input.svg` has a `<style>` element whose four selectors (a
class, an id, an attribute and a descendant) each match exactly one
element:

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 40">
  <style>
    .alpha { fill: #ff0000; }
    #beta { stroke: #0000ff; stroke-width: 2px; }
    [data-kind="gamma"] { opacity: 0.5; }
    g.delta rect { fill: #00ff00; }
  </style>
  <rect class="alpha" x="0" y="0" width="10" height="10"/>
  <rect id="beta" x="20" y="0" width="10" height="10"/>
  <circle data-kind="gamma" cx="45" cy="5" r="5"/>
  <g class="delta">
    <rect x="60" y="0" width="10" height="10"/>
  </g>
  <rect x="80" y="0" width="10" height="10"/>
</svg>
```

**The runner.** `svgo-check.mjs` was copied into each tree's `docs-site/`
and run from there:

```js
import { readFileSync, writeFileSync } from "node:fs";
import { optimize } from "svgo";
const [input, output] = process.argv.slice(2);
writeFileSync(output, optimize(readFileSync(input, "utf8")).data);
```

**`main`'s output.** The control holds: all four declarations are inlined
as `style` and no `<style>` element remains. `collapseGroups` moved
`class="delta"` onto the path.

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 40"><path d="M0 0h10v10H0z" style="fill:red"/><path d="M20 0h10v10H20z" style="stroke:#00f;stroke-width:2px"/><circle cx="45" cy="5" r="5" data-kind="gamma" style="opacity:.5"/><path d="M60 0h10v10H60z" class="delta" style="fill:#0f0"/><path d="M80 0h10v10H80z"/></svg>
```

**The result.** The output is byte-identical (sha1 `c363d59c8953…`) in all
seven trees.

**The trees really load different code.** A module-load hook
(`node --import` with `module.registerHooks`, logging every loaded URL
under the watched packages) showed what this run loads:

| Tree | `css-select` | `domutils` | `domhandler` |
|---|---|---|---|
| `main` | 6.0.0 | 3.2.2 | 5.0.3 |
| `both` | 6.0.0 | 4.1.2 | 6.0.1, nested |
| `fbboth` | 7.0.0 | 4.1.2 | 6.0.1 |

So `domutils` 4 is loaded but never called on the override path.

**Why it is never called.**

- `svgo/lib/xast.js` always passes
  `adapter: createAdapter(...)` from `lib/svgo/css-select-adapter.js`.
- `css-select`'s `convertOptionFormats` falls back to its
  `import * as DomUtils from "domutils"` only when no adapter is given.
- Every `adapter.*` call in `css-select/dist/esm` goes through
  `opts.adapter`.

**CommonJS.** `require("svgo")` resolves to `svgo/dist/svgo-node.cjs`,
which does `require("css-select")`; the ESM-only `domutils@4` is then
loaded through Node 22's `require(esm)`. It also works in all trees and
gives the same output.

### Does the docs build pass any SVG through svgo?

**No.**

- Astro reaches svgo only through `svgoOptimizer`
  (`node_modules/astro/dist/assets/svg/svgo.js`), which
  `assets/svg/utils.js:27-35` uses only when `svgOptimizer` is configured.
- `docs-site/astro.config.mjs` configures none.
- **The instrumented builds.** I made copies of `base1`, `both` and
  `fbboth`, cleared their caches, and added a temporary line to the
  installed `svgo/lib/svgo-node.js` `optimize()` that appended
  `OPTIMIZE-CALL` to a log. Each built under the module-load hook.
- **What they showed.** Each logged **0** `optimize()` calls, and the
  hook saw no `svgo`, `css-select`, `css-what`, `domutils`,
  `dom-serializer`, `domhandler`, `domelementtype`, `es-toolkit` or
  `mermaid` module loaded by Node.
- The only watched module loaded was `mermaid-isomorphic/dist`, which
  shows that the hook was active.

### Page comparison

**Builds.** The two `main` builds (`base1`, `base2`) and all five fix
trees each built 120 pages, with "All internal links are valid". Every
build logged the same two warnings: the `i18n` collection is empty, and
`/404` conflicts.

**The script.** `compare_sites.py` is PP-1053's script, extended. It
reports:

- the HTML file sets;
- per-page visible text, with each tag replaced by a space;
- Expressive Code block text;
- every inline `<svg>` element (depth-aware) after hash-name
  normalisation;
- every `*.svg` file;
- a byte comparison of every file in `dist/` after hash-name
  normalisation.

**Results, `base1` against each other tree.**

| Compared with | HTML files | Text diffs | Block diffs | Inline SVG diffs | Byte-differing files (of 292) |
|---|---|---|---|---|---|
| `base2` (control) | 120 = 120 | 0 | 0 | 0 | 0 |
| `es` | 120 = 120 | 0 | 0 | 0 | 0 |
| `dom` | 120 = 120 | 0 | 0 | 0 | 0 |
| `both` | 120 = 120 | 0 | 0 | 0 | 0 |
| `fb` | 120 = 120 | 0 | 0 | 0 | 0 |
| `fbboth` | 120 = 120 | 0 | 0 | 0 | 0 |

- **What the builds hold.** `main` has 453 Expressive Code blocks, 5309
  inline `<svg>` elements and no `*.svg` files.
- **Byte-identical without normalising.** `diff -rq` of
  `base1/docs-site/dist` against `both/docs-site/dist`, and against
  `fbboth/docs-site/dist`, reports nothing.
- **No differences to excuse.** Because there are none, no release-note
  entry is needed for any moved package.
- **Where the Mermaid diagrams are.** They are not inline `<svg>`
  elements. With `strategy: 'img-svg'` they are `data:image/svg+xml`
  URIs in `<picture><source srcset>` / `<img src>` attributes, on 5
  pages:
  - `workflow`
  - `internals`
  - `visualiser`
  - `case-study`
  - `reference/meta-directory`

  The criterion's "every inline `<svg>`" check does not see them; the
  whole-file byte check does.
- **The script detects real differences.** On a copy of `base2`'s `dist`
  with three mutations, it reported:

  | Mutation | Reported as |
  |---|---|
  | a word added to `internals` | `TEXT` |
  | an attribute added to an inline `<svg>` on `index` | `INLINE-SVG` |
  | one mermaid data-URI character changed on `workflow` | a byte difference only |

### Scratchpad scripts (never committed)

`lockdiff.py <base-lock> <fix-lock>` lists every top-level key, added,
removed and changed `packages` entry, with the fields that changed:

```python
import json, sys
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2]))
for k in sorted(set(a) | set(b)):
    if k != "packages" and a.get(k) != b.get(k):
        print("TOP-LEVEL KEY", k)
pa, pb = a["packages"], b["packages"]
for p in sorted(set(pa) | set(pb)):
    if p not in pa: print("ADDED  ", p, pb[p].get("version"))
    elif p not in pb: print("REMOVED", p, pa[p].get("version"))
    elif pa[p] != pb[p]:
        fields = sorted(f for f in set(pa[p]) | set(pb[p]) if pa[p].get(f) != pb[p].get(f))
        print("CHANGED", p, pa[p].get("version"), "->", pb[p].get("version"), fields)
```

The module-load hook, used with `PROBE_LOG=<file> node --import
file://<dir>/hook.mjs ...` or through `NODE_OPTIONS` for the build:

```js
import { registerHooks } from "node:module";
import { appendFileSync } from "node:fs";
const LOG = process.env.PROBE_LOG;
const WATCH = /\/node_modules\/(svgo|css-select|css-what|domutils|dom-serializer|domhandler|domelementtype|es-toolkit|mermaid|mermaid-isomorphic)\//;
registerHooks({
  load(url, context, nextLoad) {
    if (WATCH.test(url)) appendFileSync(LOG, `${process.pid} ${url.replace(/^.*\/node_modules\//, "")}\n`);
    return nextLoad(url, context);
  },
});
```

`compare_sites.py` adds the following to PP-1053's script (reused
unchanged for text and blocks): a depth-aware inline-`<svg>` extractor
over the raw HTML (`<(/?)svg\b[^>]*?(/?)>`), a hash normaliser
`([./_-])[A-Za-z0-9_-]{8}(\.(?:css|js|png|svg|webp|woff2?|avif|jpg|jpeg))`
→ `\1HASH\2`, a per-page comparison of the normalised inline-SVG lists, a
comparison of `*.svg` files, and a byte comparison of every file (by
normalised relative path, then normalised content).

## Code References

- `docs-site/package.json:21-33` - `overrides`; the `svgo` entry at line 27
- `docs-site/package-lock.json:3327` - `node_modules/css-select` (6.0.0; moves only on the fallback)
- `docs-site/package-lock.json:4041` - `node_modules/dom-serializer` (2.0.0; moves on both paths)
- `docs-site/package-lock.json:4067, 4079` - top-level `domelementtype` / `domhandler` (move only on the fallback)
- `docs-site/package-lock.json:4103` - `node_modules/domutils` (3.2.2)
- `docs-site/package-lock.json:4156` - `node_modules/es-toolkit` (1.49.0)
- `docs-site/astro.config.mjs:22` - `rehype-mermaid` with `strategy: 'img-svg'`; no `svgOptimizer` anywhere
- `docs-site/audit-ignores.toml:6` - `ignore = []`
- `tasks/shared/npm_audit.py:9, 38-96` - blocking severities, report and ignore parsing
- `tasks/docs.py:42-79` - `docs:audit:check`
- `mise.toml:106-110, 154-157, 170-172, 929` - `deps:install:docs`, `docs:audit:check`, `docs:check`, `default`
- `node_modules/svgo/lib/xast.js:9-14` (docs-site) - svgo always supplies its own `css-select` adapter
- `node_modules/svgo/lib/svgo/css-select-adapter.js` (docs-site) - the adapter, including its own `removeSubsets`
- `node_modules/css-select/dist/esm/index.js:3-21` (docs-site) - `DomUtils` used only as the default adapter
- `node_modules/astro/dist/assets/svg/svgo.js`, `assets/svg/utils.js:27-35` (docs-site) - svgo runs only with a configured `svgOptimizer`
- `node_modules/mermaid-isomorphic/dist/mermaid-isomorphic.js:129-134` (docs-site) - mermaid rendered in Chromium from `mermaid/dist/mermaid.js`

## Architecture Insights

- **The vulnerable code in both advisories is inert in this build.**
  - `domutils` is reached only through svgo, which Astro does not invoke
    without `svgOptimizer`. Even when svgo runs, it supplies its own
    adapter.
  - `es-toolkit` is reached only through mermaid's ESM entry. The build
    never loads it: it renders from the IIFE bundle, which carries its
    own copy.
  - So the gate is guarding the lock, not reachable behaviour, which is
    exactly what PP-1053 noted: the audit sees only the lock.
- **Byte-identical sites follow from this.** The dist trees match
  byte-for-byte, not merely in visible text, and that comes from the
  inertness above rather than from luck.
- **An override can move more than it names.** npm prunes packages left
  without dependents and rehoists their replacements, so the lock moves
  can reach beyond the overridden package. A lock criterion that
  enumerates entries is brittle. One phrased as "the overridden package
  and packages reached only through it (`npm ls`)" is robust, and it is
  how the item already phrases the fallback.

## Historical Context

- `meta/work/PP-1060-the-domutils-and-es-toolkit-advisories-fail-the-docs-audit.md` - the work item. Its lock-diff prediction for the override (top-level `dom-serializer` unchanged, `dom-serializer@3` nested under `domutils`) is contradicted above.
- `meta/research/codebase/2026-12-22-PP-1053-resolving-the-parse5-advisory.md` - source of the throwaway-copy method and `compare_sites.py`.
- `meta/plans/2026-12-22-PP-1053-resolving-the-parse5-advisory.md` - the baseline-workspace and `compare_locks.py` approach. Its D2 (write the lock with npm 11.21.3) applies here unchanged.

## Related Research

- `meta/research/codebase/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`
- `meta/research/codebase/2026-07-10-PP-699-documentation-site-for-docs-tree.md`

## Open Questions

1. **Override or fallback?** The override passes everything except the
   item's literal lock-diff criterion, which predicted a lock shape npm
   cannot produce. Options:
   - **(a) Take the fallback, as the item's rule says.** It passes every
     criterion as written. It is a coherent tree: `css-select@7` is the
     release built for `domutils@4`. It is the tree a future `svgo` with
     `css-select ^7` would give, so the follow-up that removes the
     override becomes a pure deletion. It also stops `css-select` being
     flagged.

     The cost is a larger `package.json` change (the `svgo` entry
     restructured) and a larger lock change: `css-select`, `domutils`,
     `dom-serializer`, `domhandler` and `domelementtype` move a major
     each, with three nested additions.
   - **(b) Amend the preferred path's lock criterion** to "`es-toolkit`,
     `domutils`, and packages that `npm ls` shows are reached only
     through `domutils`". It keeps the one-line `package.json` change and
     moves fewer top-level entries. But it forces `domutils@4` under a
     `css-select@6` that declares `^3.2.2`, a mix that is harmless only
     because svgo never uses css-select's default adapter.
2. **GHSA-67qx-9g9r-35qr.** The item names two blocking advisories; there
   are now three. Either `domutils` path fixes all three, but the item's
   summary, its reproduction ("the gate fails naming exactly these two")
   and the first acceptance criterion should mention GHSA-67qx too.
3. **The SVG criterion's reach.** The page comparison's "every `*.svg`
   file and every inline `<svg>` element" does not cover the mermaid
   diagrams, which are `data:` URIs inside attributes; the site has no
   `*.svg` files. A whole-file byte comparison does cover them, and it
   found nothing. The plan should use it, or extend the SVG check to
   `data:image/svg+xml` URIs.
4. **Not yet run.** `mise run docs:audit:check`, `mise run docs:check` and
   the bare `mise run` were not run in this workspace, to leave its
   `docs-site/` untouched. Their substance (the gate's functions over
   `npm audit --json`, the build with link validation, and `npm ci`) was
   run in the throwaway trees. The implementation must still run the
   `mise` tasks and re-run the audit before merging.
5. **Mermaid's bundled `es-toolkit@1.45.1`.** It sits inside the
   advisory's range but is invisible to npm audit, and it does not
   include the affected `compat/template`. This is out of scope, and
   noted only so that nobody reads the lock update as changing what
   mermaid runs.
