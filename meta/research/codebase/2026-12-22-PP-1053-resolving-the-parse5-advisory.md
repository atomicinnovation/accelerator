---
type: "codebase-research"
id: "2026-12-22-PP-1053-resolving-the-parse5-advisory"
title: "Resolving the parse5 advisory in the docs-site dependency tree"
date: "2026-12-22T00:43:25+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1053"
parent: "work-item:PP-1053"
topic: "Resolving the parse5 advisory in the docs-site dependency tree"
tags: ["research", "codebase", "docs-site", "npm", "audit", "advisories", "parse5", "hast-util-raw", "expressive-code", "tasks"]
revision: "a71549013861cb69caf590749feeee1e7832d959"
repository: "accelerator"
last_updated: "2026-12-22T00:43:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Resolving the parse5 advisory in the docs-site dependency tree

**Date**: 2026-12-22T00:43:25+00:00
**Author**: Toby Clemson
**Git Commit**: a71549013861cb69caf590749feeee1e7832d959
**Branch**: none (jj workspace `docs-parse5`, child of `main` at 7b7fb0f6ceee)
**Repository**: accelerator

## Research Question

For PP-1053 (the parse5 advisory GHSA-wp8c-jm64-5g84 fails
`docs:audit:check`):

- How does `docs-site` declare and lock its dependencies?
- How do `docs:audit:check`, `docs:audit:fix`, `docs:build` and
  `docs:generate:check` run, in `tasks/` and `mise.toml`?
- How is `audit-ignores.toml` read?
- Which packages pull in `parse5` and `entities`?
- Does a targeted `npm update hast-util-from-html hast-util-raw` produce
  exactly the allowed lock moves?
- How can the built site be compared against `main`'s with tools the repo
  already has?

## Summary

**The lock moves are clean.** The targeted update produces exactly the
four version moves the work item allows, and nothing else, provided npm 11
writes the lock:

| Package | From | To |
|---|---|---|
| `hast-util-from-html` | 2.0.3 | 2.1.0 |
| `hast-util-raw` | 9.1.0 | 9.2.2 |
| `parse5` | 7.3.0 | 8.1.1 |
| `entities` | 6.0.1 | 9.0.0 |

- `package.json` stays unchanged, nothing is added or removed, and
  `dom-serializer/node_modules/entities@4.5.0` stays put.
- The gate's own logic, run over the new `npm audit --json`, reports
  nothing blocking.
- One snag with the repo's pinned npm 10.9.9: the same command also strips
  the `libc` field from 20 Linux native-binding entries. The committed lock
  carries those fields because npm 11 (Dependabot) wrote it. Versions are
  unaffected.

**But the docs build then fails.** It is the same failure the earlier
`npm audit fix` hit: `rehype-expressive-code` throws "Cannot read
properties of undefined (reading 'type')" on
`reference/skills/github/respond-to-pr.md`. The cause sits entirely inside
the allowed set, not in the unrelated packages `npm audit fix` moved:

1. `starlight-image-zoom` inserts `rehype-raw` into the Markdown pipeline
   **before** Expressive Code runs.
2. `hast-util-raw` 9.2.x (the parse5-8 line) rewrote how it feeds text to
   parse5. It now drops the empty text node inside an empty fenced code
   block, which 9.1.0 kept.
3. `rehype-expressive-code` reads `code.children[0].type` without a guard.
   This is true in both 0.44.1, which is locked, and 0.44.4, the latest.

The only empty fenced blocks in the whole site are two leftovers in
`skills/github/respond-to-pr/SKILL.md` (lines 319-320 and 358-359). That
makes the work item's Assumption ("the failure came from the unrelated
packages") false, and its re-scope trigger ("if parse5 8 alone breaks the
build ... stop and re-scope") fires.

**Experiment: removing the two empty fences.** In the throwaway copy only,
I removed the two empty fences from the generated page. The build then
passed with all 120 pages, and link validation passed too. Compared with
`main`'s build:

- The HTML file set is identical.
- Visible text is identical on every page, provided tags are treated as
  word separators (see below).
- Expressive Code block counts and texts are identical everywhere except
  `respond-to-pr`, which has 20 blocks instead of 22. The two missing
  blocks are the empty ones.
- The only other markup difference is whitespace inside the 91 Markdown
  tables on 33 pages. `main`'s parser foster-parents the newlines between
  table tags out in front of the `<table>`; the new one leaves a `\n`
  between each table tag.
- Content-hashed asset names are identical even before normalisation.

Removing the fences contradicts the work item's acceptance criterion that
`respond-to-pr` holds as many Expressive Code blocks as on `main`, so this
needs a decision (see Open Questions).

## Detailed Findings

### How docs-site declares and locks dependencies

- `docs-site/package.json:11-20` has eight `dependencies` and nothing
  else: no `devDependencies`, no `engines`, no `packageManager`.
  `@astrojs/markdown-remark ^7.3.1` is a direct dependency.
- `docs-site/package.json:21-32` holds the `overrides`:
  - `astro-rehype-relative-markdown-links` gets `{ astro: "$astro", zod: "4.6.7" }`.
  - `devalue ^5.9.3`, `svgo ^4.1.0` and `js-yaml ^4.3.2` are overridden at the top level.
  - `gray-matter` gets `{ js-yaml: "^3.15.2" }`.

  No file records why. JSON cannot carry comments, and the PR descriptions
  under `meta/prs/` are the only history.
- `docs-site/package-lock.json:4` declares `lockfileVersion` 3.
- Node is pinned at `mise.toml:11` (`22.23.4`). npm is not pinned, so it
  is the npm bundled with that Node: **10.9.9**.
- There is no `.npmrc`, `.nvmrc` or `.node-version`.
- The committed lock was last written by npm 11. Dependabot's
  `f9eea95268c7` and the Astro bump `fdf43f946441` carry `"libc"` fields
  (20 of them). The hand-made bump `2e4de8872816` (dompurify) kept them,
  with a 6-line diff.
- `deps:install:docs` (`mise.toml:106-110`, `tasks/deps.py:222-225`) runs
  `npm --prefix docs-site ci`. Its sources are `docs-site/package.json` and
  `docs-site/package-lock.json`; its output is
  `docs-site/node_modules/.package-lock.json`.
- npm 10.9.9 `npm ci` accepts the npm-11-written lock. I verified that it
  installs 512 packages and leaves the lock byte-identical.

### How the docs tasks run

Every docs task calls `npm --prefix docs-site ...` from the repository
root. Paths come from `tasks/shared/paths.py:10-17`: `DOCS_SITE`,
`DOCS_AUDIT_IGNORES` and `DOCS_GENERATED_DIR`.

| Task | mise.toml | Implementation | Depends on | Runs |
|---|---|---|---|---|
| `docs:audit:check` | 154-157 | `tasks/docs.py:42-79` | `deps:install:docs` | `npm audit --json`, then the gate below |
| `docs:audit:fix` | 159-168 | `tasks/docs.py:82-85` | `deps:install:docs` | `npm audit fix`, across the whole tree |
| `docs:generate` | 119-131 | `tasks/docs.py:88-93`, `tasks/shared/skill_pages.py:224-243` | `deps:install:python` | Rewrites `docs-site/src/content/docs/reference/skills/` (gitignored) from each `SKILL.md` |
| `docs:build` | 133-147 | `tasks/docs.py:24-27` | `deps:install:docs-playwright`, `docs:generate` | `astro build` into `docs-site/dist/`; starlight-links-validator makes it strict |
| `docs:generate:check` | 149-152 | `tasks/docs.py:96-133` | `docs:generate` | Compares the set of generated page files against the `plugin.json` skills |
| `docs:check` | 170-172 | (no `run`) | `docs:build`, `docs:generate:check`, `docs:audit:check` | — |

- `docs:audit:fix` is kept out of the aggregate `fix` on purpose; the
  comment at `mise.toml:159-160` says why.
- `docs:generate:check` compares file sets only, not page content. The
  dependency move cannot affect it.
- `docs:check` is not part of `check` (`mise.toml:905-907`), but it is part
  of the bare `default` (`mise.toml:909-911`). In CI it is the `check-docs`
  job (`.github/workflows/main.yml:789-817`), which `ci-passed` requires.
- `docs:build` also feeds `build-docs` and `deploy-docs`
  (`.github/workflows/main.yml:1357-1419`).
- `deps:install:docs-playwright` (`tasks/deps.py:228-233`) installs
  Chromium for `rehype-mermaid`.
- The `editUrl` in generated pages and Starlight's `lastUpdated` both depend
  on the checkout. Build both trees of a comparison the same way.

### How `audit-ignores.toml` is read

- **File format.** The file is a top-level `ignore` array of
  `{ id, reason }` tables (`docs-site/audit-ignores.toml:1-6`). The
  review-by date is not its own field: it lives inside `reason` as
  `review-by: YYYY-MM-DD`.
- **`parse_ignores`** (`tasks/shared/npm_audit.py:77-96`) reads the file:
  - It parses it with `tomllib`.
  - An entry needs an `id`.
  - A blank `reason` raises `IgnoreListError`.
  - A missing `review-by:` (regex at line 11) also raises `IgnoreListError`.
  - Each entry becomes an `AdvisoryIgnore(ghsa_id, reason, review_by)`
    (lines 25-35). It suppresses only its own GHSA id, and only while
    `review_by >= today`.
- **`parse_report`** (`npm_audit.py:38-55`) reads npm's output:
  - It walks `vulnerabilities[*].via`.
  - It keeps only `via` entries that are dicts. String `via` entries such
    as `hast-util-from-html` → `parse5` are skipped.
  - It deduplicates by GHSA id.

  So a passing run names nothing, and a failing one names only the advisory
  packages themselves.
- **What blocks.** `BLOCKING_SEVERITIES = {"high", "critical"}`
  (`npm_audit.py:9`). Lapsed ignores are checked first (`tasks/docs.py:59-67`)
  and fail the gate even when no matching advisory exists.
- **Tests.**
  - `tests/unit/tasks/test_npm_audit.py` and
    `tests/unit/tasks/test_docs_audit_check.py` cover the gate. The latter
    pins today to 2026-10-03, so it never sees the real entry lapse.
  - `tests/unit/tasks/test_docs_generate_check.py` covers
    `docs:generate:check`.
- **Today's audit output.**
  - On `main`, `npm audit` flags `parse5` (high), with `hast-util-from-html`
    and `hast-util-raw` high through it. The rest is moderate or low: a
    `css-what` chain through `css-select`, `svgo`, `astro` and the Starlight
    packages, and a `katex` / `mermaid` chain.
  - The picomatch advisory GHSA-fc5q-39xc-vjpf does not appear in the
    current audit output at all. Its ignore is unused, but it still lapses
    on 2027-01-03, because lapse is checked independently.

### Which packages pull in parse5 and entities

`npm ls parse5 entities hast-util-from-html hast-util-raw --all` on `main`:

```
@astrojs/markdown-remark@7.3.1
├─┬ hast-util-from-html@2.0.3 ── parse5@7.3.0 ── entities@6.0.1
└─┬ rehype-raw@7.0.0 ── hast-util-raw@9.1.0 ── parse5@7.3.0 (deduped)
astro@7.4.13 ── svgo@4.1.0 (overridden) ── css-select@6.0.0 ── domutils@3.2.2
   ── dom-serializer@2.0.0 ── entities@4.5.0
rehype-mermaid@3.0.0 ── hast-util-from-html-isomorphic@2.0.0 ── hast-util-from-html (deduped)
starlight-links-validator@0.26.0 ── hast-util-from-html (deduped)
```

- **Declared ranges.** Every dependent's range already admits the new
  versions:

  | Dependent | Declares |
  |---|---|
  | `@astrojs/markdown-remark@7.3.1` | `hast-util-from-html ^2.0.3` |
  | `starlight-links-validator@0.26.0` | `hast-util-from-html ^2.0.3` |
  | `hast-util-from-html-isomorphic@2.0.0` | `hast-util-from-html ^2.0.0` |
  | `rehype-raw@7.0.0` | `hast-util-raw ^9.0.0` |

- **Upstream releases.**
  - `hast-util-from-html` 2.1.0 (2026-11-06) needs `parse5 ^8.0.0`.
  - `hast-util-raw` 9.2.0 needs `parse5 ^8.0.0`; 9.2.1 and 9.2.2 need
    `^8.1.0`.
  - `hast-util-raw` 9.1.1 (2026-11-06) also exists, but it is inside the
    flagged range.
  - `parse5@8.1.1` needs `entities ^9.0.0`.
  - `entities@9.0.0` declares `engines.node >=20.19.0`, which the pinned
    Node 22.23.4 meets.
- **Who parses HTML during the build.** These are the parse5 consumers:
  - `@astrojs/markdown-remark/dist/index.js:83` appends `rehypeRaw` as the
    last step before stringify.
  - `@astrojs/markdown-remark/dist/highlight.js:49` calls `fromHtml`. It is
    unused here, because Expressive Code turns Shiki highlighting off.
  - `starlight-image-zoom/libs/processor.ts:15` pushes
    `rehypeMetaString, rehypeRaw, rehypeStarlightImageZoom` onto
    `rehypePlugins`, so `rehype-raw` runs **before** `rehype-expressive-code`.
  - `rehype-mermaid/dist/rehype-mermaid.js:285` parses the SVGs it renders.
  - `starlight-links-validator/libs/markdown.ts` uses
    `hast-util-from-html`.

### The targeted update (run in a throwaway copy)

**Method.**

- I made two throwaway roots, `base` and `fix`, under the scratchpad. Each
  held copies of `.claude-plugin/`, `skills/`, `assets/`,
  `cli/visualiser/frontend/public/fonts/` and `docs-site/`, without
  `node_modules/`, `dist/` or generated pages. The copies are needed
  because `docs-site/src/fonts` and the logo and screenshot files are
  symlinks into those directories.
- I generated the pages into each copy with
  `invoke docs.generate --repo-root <copy>`, which gave 85 skill pages plus
  the index. The workspace's own files were left untouched.
- I ran `npm ci` in each copy with the pinned Node 22.23.4 / npm 10.9.9.

**With pinned npm 10.9.9.**
`npm update hast-util-from-html hast-util-raw`:

- leaves `package.json` byte-identical;
- moves exactly the four entries in the Summary table, and nothing is
  added or removed;
- also deletes the `libc` field from 20 Linux optional native-binding
  entries. They are `@astrojs/compiler-binding-linux-*`,
  `@rolldown/binding-linux-*`, `astro/node_modules/@bruits/satteri-linux-*`
  and `astro/node_modules/@rolldown/binding-linux-*`. Their versions do not
  change. The diff is 92 changed lines.

**With npm 11** (`npx -y npm@11 update hast-util-from-html hast-util-raw`,
npm 11.21.3):

- moves the same four entries and nothing else;
- gives a 32-line diff: each entry's `version`, `resolved` and
  `integrity`; the `parse5` ranges in `hast-util-from-html` and
  `hast-util-raw`; the `entities` range in `parse5`; and the `engines` of
  `entities`.
- pinned npm 10.9.9 `npm ci` then reinstalls from this lock without
  rewriting it.

**After the update, either way:**

- `npm ls parse5` shows only `parse5@8.1.1`, under `hast-util-from-html@2.1.0`
  and, deduped, under `hast-util-raw@9.2.2`.
- `dom-serializer/node_modules/entities` stays 4.5.0.
- Feeding the new `npm audit --json` through `parse_ignores`,
  `blocking_advisories` and `lapsed_ignores` (dated 2026-12-22) gives no
  blocking advisories and no lapsed ignores. The remaining findings are
  the moderate and low ones listed above.

The lock-file criterion's "reached only through those four" clause never
comes into play, because no other entry changes version or is added or
removed.

### Why the build fails under parse5 8, and why it is not unrelated packages

**What fails.** `astro build` in the `fix` copy fails while syncing
content:

```
TypeError: Failed to parse Markdown file ".../reference/skills/github/respond-to-pr.md":
Cannot read properties of undefined (reading 'type')
    at getCodeBlockInfo (rehype-expressive-code/dist/index.js:19:12)
```

**The unguarded read.** `rehype-expressive-code/dist/index.js:12-20` reads
`const text = code.children[0]; if (text.type !== "text") return;`, with
no guard for a `<code>` that has no children. The latest release, 0.44.4,
has the same code. `astro-expressive-code@0.44.1` (via
`@astrojs/starlight@0.42.0`, which declares `^0.44.0`) pulls in
`rehype-expressive-code@0.44.1`.

**The probe.** I used `createMarkdownProcessor` with `rehype-raw` and a spy
plugin on `` ```\n``` ``:

| Copy | `hast-util-raw` | `<code>` children after rehype-raw |
|---|---|---|
| `base` | 9.1.0 | `[{"type":"text","value":""}]` |
| `fix` | 9.2.2 | `[]` |

Without `rehype-raw`, both copies produce the empty text node.

**Why `hast-util-raw` changed.** It went from injecting one character token
per text node (9.1.0) to splitting the value into whitespace and
non-whitespace runs and feeding each to the tokenizer (9.2.x, in its text
handler in `lib/index.js`). An empty string yields no tokens and so no
node.

**Other inputs.** A fence holding a single space survives, as `" \n"`. An
empty fence with a language (```` ```text ````) is dropped too.

**Where the empty fences are.**

- A scan of every `*.md` and `*.mdx` under `docs-site/src/content/docs/`,
  with the generated pages included, found only two empty fenced blocks.
  Both are in the generated `respond-to-pr.md`, coming from
  `skills/github/respond-to-pr/SKILL.md:319-320` and `:358-359`.
- `jj file annotate` shows how they arose. The opening fence lines 320 and
  359 date from 2026-03-18. The closing fence lines 319 and 358 came with
  the 2026-06-27 change that moved the `AskUserQuestion` prose out of a
  fenced block.
- They are therefore leftovers. On `main` they render as two empty
  Expressive Code frames.

**What this rules out.** This shows the failure seen after `npm audit fix`
does not need any package outside the allowed four: `hast-util-raw` 9.2.x
alone triggers it. It does not prove that `npm audit fix` caused the
failure the same way, because that diff was not kept, but it reproduces
the identical error and stack.

### Build comparison with the empty fences removed (throwaway copy only)

- **The experiment.** I deleted the two `` ```\n``` `` pairs from the
  generated `respond-to-pr.md` in the `fix` copy and rebuilt. It built 120
  pages and exited 0, with links validated.
- **File set.** The 120 `*.html` files are identical in both builds.
- **Expressive Code blocks.** `main` has 455 elements with the
  `expressive-code` class. The count and each block's visible text are
  identical on every page except `reference/skills/github/respond-to-pr/index.html`,
  which has 22 blocks on `main` and 20 here. The two missing blocks are the
  empty ones, which carry no text.
- **Visible text.** It is identical on all 120 pages, `respond-to-pr`
  included, **if each tag is replaced by a space** before whitespace is
  collapsed.
  - With tags simply deleted, as the criterion literally words it, 33
    pages "differ".
  - The cause is that `main` has no whitespace between adjacent table
    cells. Cell texts such as `Noun group` + `Verbs` concatenate to
    `groupVerbs` on `main` and to `group Verbs` in the fix.
  - Every one of the 33 differences disappears once whitespace is ignored.
- **Other markup.** After collapsing inter-tag whitespace, only
  `respond-to-pr` differs, through the two removed empty blocks. The raw
  differences, all in Markdown tables (91 tables across 33 pages), are:

  | Kind | Count |
  |---|---|
  | `\n` inserted after `</td>` | 1496 |
  | `\n` inserted after `<tr>` / `</tr>` | 685 each |
  | `\n` inserted after `</th>` | 233 |
  | `\n` inserted after `<table>` / `<thead>` / `</thead>` | 91 each |
  | `\n` inserted after `<tbody>` / `</tbody>` | 89 each |
  | run of ten `\n` after the preceding element collapsed to one `\n` | 93 |

  The runs are `main`'s foster-parented whitespace in front of each table.
  Asset hashes match without normalisation.

### Comparing two builds with tools the repo already has

**What is available.**

- No HTML library is installed on the Python side: `pyproject.toml` and
  `uv.lock` have no BeautifulSoup, lxml, html5lib or selectolax.
- The pinned Python 3.14 standard library has `html.parser.HTMLParser`.
  With `convert_charrefs=True` it decodes entities. It does not depend on
  parse5, so it reads both builds the same way.
- On the Node side, `docs-site`'s own `parse5` and `hast-util-*` are the
  very packages that change, so they should not be used to compare.
- No existing script diffs `docs-site/dist`.

**The script.** This is what produced the figures above. Run it as
`python3 compare_sites.py <main-dist> <fix-dist>`:

```python
import re, sys
from html.parser import HTMLParser
from pathlib import Path

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "source", "track", "wbr"}
HIDDEN = {"script", "style"}

def collapse(text):
    return " ".join(text.split())

class PageReader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text, self.blocks, self.open_blocks, self.stack = [], [], [], []
        self.hidden_depth = 0

    def emit(self, data):
        if not self.hidden_depth:
            self.text.append(data)
            for block in self.open_blocks:
                block.append(data)

    def handle_starttag(self, tag, attrs):
        self.emit(" ")
        if tag in VOID:
            return
        classes = (dict(attrs).get("class") or "").split()
        starts_block = "expressive-code" in classes and not self.open_blocks
        self.stack.append((tag, starts_block))
        if starts_block:
            self.open_blocks.append([])
        if tag in HIDDEN:
            self.hidden_depth += 1

    def handle_endtag(self, tag):
        self.emit(" ")
        if tag in VOID:
            return
        while self.stack:
            open_tag, starts_block = self.stack.pop()
            if open_tag in HIDDEN:
                self.hidden_depth -= 1
            if starts_block:
                self.blocks.append(collapse("".join(self.open_blocks.pop())))
            if open_tag == tag:
                break

    def handle_data(self, data):
        self.emit(data)

def read(path):
    reader = PageReader()
    reader.feed(path.read_text())
    reader.close()
    return collapse("".join(reader.text)), reader.blocks

def pages(root):
    return {p.relative_to(root).as_posix() for p in root.rglob("*.html")}

main_root, fix_root = map(Path, sys.argv[1:3])
print("file sets equal:", pages(main_root) == pages(fix_root))
for name in sorted(pages(main_root) & pages(fix_root)):
    (main_text, main_blocks), (fix_text, fix_blocks) = (
        read(main_root / name), read(fix_root / name))
    if main_text != fix_text:
        print("TEXT", name)
    if main_blocks != fix_blocks:
        print("BLOCKS", name, len(main_blocks), len(fix_blocks))
```

**Listing the remaining differences.**

- Normalise content-hashed names, e.g.
  `re.sub(r"([./_-])[A-Za-z0-9_-]{8}(\.(?:css|js|png|svg|webp|woff2?))", r"\1HASH\2", html)`.
- Then collapse `>\s+<` to `><` and diff.
- In this experiment the hashes were identical anyway.

**Building `main`'s tree for comparison.**

- Build it from a clean jj workspace or a throwaway copy, never in the fix's
  `docs-site/`, because `docs:build` overwrites `dist/`.
- `lastUpdated: true` (`docs-site/astro.config.mjs:38`) reads VCS
  timestamps, so build both from checkouts of the same kind.

## Code References

- `docs-site/package.json:11-32` - dependencies and the existing targeted overrides
- `docs-site/package-lock.json:4124, 4585, 4725, 6890` - the `entities`, `hast-util-from-html`, `hast-util-raw` and `parse5` entries that move
- `docs-site/package-lock.json:4055` - `node_modules/dom-serializer/node_modules/entities` (4.5.0), which must not move
- `docs-site/audit-ignores.toml:1-6` - ignore list (one picomatch entry, review-by 2027-01-03)
- `docs-site/astro.config.mjs:18-39` - Markdown and Expressive Code configuration; `starlightImageZoom()` at line 73
- `mise.toml:11` - Node 22.23.4 pin (npm 10.9.9 bundled)
- `mise.toml:106-172` - `deps:install:docs*`, `docs:generate`, `docs:build`, `docs:generate:check`, `docs:audit:check`, `docs:audit:fix`, `docs:check`
- `mise.toml:905-911` - `check` (no docs) and `default` (includes `docs:check`)
- `tasks/docs.py:24-27, 42-79, 82-85, 96-133` - build, audit gate, audit fix, generate check
- `tasks/deps.py:222-233` - `npm ci` and Playwright Chromium install
- `tasks/shared/npm_audit.py:9-96` - severities, report and ignore parsing, lapse rule
- `tasks/shared/skill_pages.py:93-111, 224-243` - body sanitising and page generation
- `skills/github/respond-to-pr/SKILL.md:319-320, 358-359` - the two empty fenced blocks
- `.github/workflows/main.yml:789-817, 1357-1419` - `check-docs`, `build-docs`, `deploy-docs`
- `node_modules/starlight-image-zoom/libs/processor.ts:15` (docs-site) - `rehypeRaw` inserted ahead of Expressive Code
- `node_modules/rehype-expressive-code/dist/index.js:12-20` (docs-site) - the unguarded `code.children[0].type`
- `node_modules/@astrojs/markdown-remark/dist/index.js:83` (docs-site) - final `rehypeRaw` before stringify

## Architecture Insights

- **Two rehype-raw passes.** The docs pipeline runs `rehype-raw` twice: once
  early, injected by `starlight-image-zoom`, and once late, by
  `@astrojs/markdown-remark`. Any change in `hast-util-raw` therefore
  reaches every downstream rehype plugin, Expressive Code included, and not
  only the final serialisation.
- **The audit gate only sees the lock.** It is deliberately driven by the
  committed lock: `docs:audit:check` depends on `npm ci`. Any fix has to
  land in `package-lock.json`. Locally installed trees do not count.
- **Which npm writes the lock matters.** It is not pinned. npm 10.9.9, which
  ships with the pinned Node, and npm 11, which Dependabot uses, serialise
  `libc` differently. A lock written with the pinned toolchain therefore
  carries unrelated churn unless that churn is reverted.

## Historical Context

- `meta/work/PP-1053-the-parse5-advisory-fails-the-docs-audit.md` - the work item. Its Assumption about the cause of the `npm audit fix` build failure is contradicted above.
- `meta/reviews/work/PP-1053-the-parse5-advisory-fails-the-docs-audit-review-1.md` - the review of the work item.
- `meta/prs/136-description.md` - introduced the dated `audit-ignores.toml` gate.
- `meta/prs/232-description.md`, `meta/prs/277-description.md` - added and re-dated the picomatch ignore.
- `meta/plans/2026-09-09-PP-714-template-resolution-wrong-plugin-root.md` (~line 630) - earlier docs-site advisories (js-yaml, sharp, smol-toml, svgo), the likely origin of the overrides.
- `meta/decisions/ADR-0056-astro-starlight-for-documentation-site.md` - the choice of Starlight, and with it Expressive Code.
- `meta/research/codebase/2026-10-09-PP-755-scheduled-advisory-and-age-guards.md` - advisory guards for the vendored pins.

## Related Research

- `meta/research/codebase/2026-07-10-PP-699-documentation-site-for-docs-tree.md`
- `meta/research/codebase/2026-10-09-PP-755-scheduled-advisory-and-age-guards.md`

## Open Questions

1. **What to do about the build failure.** The work item's re-scope trigger
   fires: the preferred shape is clean at the lock level but breaks the
   build through parse5 8's `hast-util-raw`. Options:
   - **(a) Remove the two leftover empty fences** from
     `skills/github/respond-to-pr/SKILL.md`. This is verified to build, and
     the comparison is clean apart from the two empty blocks. But it widens
     the change to skill content and breaks the "as many Expressive Code
     blocks as `main`" criterion by two.
   - **(b) Fill or mark the fences.** A fence holding a single space
     survives. That keeps the count, but it is a content hack.
   - **(c) Have `sanitise_body` drop empty fences** in
     `tasks/shared/skill_pages.py`. This has the same output effect as (a)
     and needs a TDD change in `tasks/`.
   - **(d) Wait for, or report, an upstream guard** in
     `rehype-expressive-code` (`getCodeBlockInfo`) or `hast-util-raw`
     (dropping empty text). Neither has one at the latest releases.
   - The `overrides` fallback does not help: it puts parse5 8 under
     `hast-util-raw@9.1.0`, which declares `^7.0.0`. Work item says any
     build failure under parse5 8 means re-scoping, not falling back.

   Any of these needs the work item's scope or criteria amended first.
2. **How the lock gets written.** The npm 10.9.9 run strips `libc` from 20
   entries. Either run the update with npm 11
   (`npx -y npm@11 update hast-util-from-html hast-util-raw`, an unpinned
   tool), or keep only the four package hunks of the npm 10.9.9 diff. Both
   give the 32-line diff.
3. **Wording of the page-text criterion.** "HTML tags stripped, whitespace
   collapsed" taken literally reports 33 pages as different, all because of
   table whitespace. The comparison should replace each tag with a space,
   or compare with whitespace removed.
4. **The picomatch ignore.** GHSA-fc5q-39xc-vjpf is no longer reported by
   `npm audit`, yet its ignore still lapses on 2027-01-03. If this item
   merges after that date, the entry needs re-checking, or removing as
   unused.
