---
title: Design CLI
---

`accelerator design` is the sub-binary the two design skills
(`inventory-design`, `analyse-design-gaps`) use to validate what they are
about to crawl, resolve how to authenticate to it, check what they are about
to write, and explain a fallback to the code-only crawler. It is plumbing
rather than a feature you reach for directly: skills invoke it through the
`!`-preprocessor and fenced command blocks (see
[Anatomy of a skill invocation](internals.md#anatomy-of-a-skill-invocation)).
Running it by hand is mainly useful for reproducing what a skill did.

| Subcommand           | What it does                                                             |
|----------------------|--------------------------------------------------------------------------|
| `validate-source`    | Whether a URL or repository path may be inventoried                      |
| `resolve-auth`       | Which authentication mode the `ACCELERATOR_BROWSER_*` environment selects |
| `scrub-secrets`      | Whether a produced artefact repeats a configured credential              |
| `notify-downgrade`   | The notice explaining a fallback to the code-only crawler                |
| `audit-cue-phrases`  | Whether every substantive H2 section of a gap document carries a cue phrase |

See [Internals](internals.md#terminal-invocation) for how to reach
`accelerator` at all from a terminal; everything below assumes that's set up.

## Exit codes

Every subcommand uses the same three, which is what lets a caller tell "the
tool worked and refused your input" from "the tool broke" from "you invoked it
wrongly":

| Exit | Meaning                                                          |
|------|-------------------------------------------------------------------|
| 0    | Accepted                                                          |
| 1    | Evaluated and rejected — a verdict about the input                |
| 2    | Usage error — a malformed invocation the tool could not interpret |

`scrub-secrets` and `audit-cue-phrases` previously conflated the last two on
exit 1. A file path naming nothing readable is now exit 2, because the
argument cannot be interpreted as a file to scan at all.

## `validate-source`

```bash
accelerator design validate-source https://prototype.example.com
accelerator design validate-source http://10.0.0.1 --allow-internal
accelerator design validate-source http://example.com --allow-insecure-scheme
accelerator design validate-source ./src/pages
```

Accepts `https://` to a public host, any loopback destination on either
scheme, `about:blank`, and a path that exists as a directory. Refuses
`file://`, `javascript:`, `data:`, `chrome://`, other `about:` URLs, any
userinfo segment, and any path containing `..`.

Two flags recover otherwise-refused locations:

| Flag                       | Recovers                                              |
|----------------------------|-------------------------------------------------------|
| `--allow-internal`         | Private, link-local and reserved addresses            |
| `--allow-insecure-scheme`  | `http://` to a public host                            |

### What changed from the shell implementation

The reachability check now parses the host as an address rather than matching
it with regular expressions, which **narrows the accepted set** in two
different ways.

Some addresses are now classified as internal and so are refused *unless* you
pass `--allow-internal`. These were accepted unconditionally before:

- IPv4-mapped and IPv4-compatible IPv6 forms (`::ffff:10.0.0.1`,
  `::169.254.169.254`)
- IPv6 unique-local (`fc00::/7`) and site-local (`fec0::/10`)
- Carrier-grade NAT (`100.64.0.0/10`), and the other reserved ranges
  (`192.0.0.0/24`, `198.18.0.0/15`, `240.0.0.0/4`, multicast), the
  documentation ranges (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`,
  `2001:db8::/32`, `3fff::/20`) and benchmarking `2001:2::/48`
- Any IPv6 address outside global unicast (`2000::/3`), such as discard-only
  `100::/64` and local-use NAT64 (`64:ff9b:1::/48`)
- The transition encodings that embed an IPv4 address — 6to4 (`2002::/16`),
  Teredo (`2001::/32`), NAT64 (`64:ff9b::/96`) and IPv4-translated
  (`::ffff:0:a.b.c.d`) — classified on the address they carry

Other hosts are refused **unconditionally, with no flag that recovers them**,
because they are alternate numeric encodings rather than addresses the tool
can reason about — decimal (`2130706433`), hexadecimal (`0x7f000001`) and
zero-padded octal (`0177.0.0.1`, `127.0.0.01`) forms, including a non-first
octal octet. Rewrite the location in dotted-quad form.

Two things were **widened**, and need no flag where they previously did:

- The whole of `127.0.0.0/8` and `::1`, not only the literal strings
  `localhost` and `127.0.0.1`. A loopback destination is the local machine
  talking to itself.
- `::ffff:127.0.0.1`, which unwraps to a loopback address.

One was narrowed with no recovery: the unspecified address (`0.0.0.0`, `::`)
names no host, so there is nothing for `--allow-internal` to recover into.

### What this check does not cover

The same verdict now classifies **every `navigate`** — its initial URL and every
redirect hop — and every `links` destination per request in a crawl, not only
where a crawl begins. Two residuals remain open, so this is not end-to-end SSRF
safety:

- It is **pre-resolution**. A public hostname resolving to `169.254.169.254`
  still passes, and nothing re-checks after DNS. Because a navigation target is
  attacker-influenced rather than operator-supplied, an attacker who controls a
  hostname's DNS (rebinding) bypasses classification.
- It does not classify **page subresources** (`<img>`, `<script>`, XHR/`fetch`),
  only navigations and followed links, so a hostile page can still read an
  internal or metadata response into the DOM through a subresource.

It also does not confirm a path location lies inside a repository.

## `resolve-auth`

```bash
accelerator design resolve-auth
```

Prints `header`, `form` or `none`. `ACCELERATOR_BROWSER_AUTH_HEADER` wins over
the form-login trio, warning on stderr about the variables it is ignoring. All
three of `ACCELERATOR_BROWSER_USERNAME`, `ACCELERATOR_BROWSER_PASSWORD` and
`ACCELERATOR_BROWSER_LOGIN_URL` give `form`; none of them gives `none`. Some
but not all is exit 2, naming the missing variables.

`header` mode requires **both** `ACCELERATOR_BROWSER_AUTH_HEADER` (the bearer
pair) and `ACCELERATOR_BROWSER_LOCATION` (the crawl's `[location]`, which keys
the allowlist); a header set without a location is refused at exit 2. The daemon
injects the header on requests whose origin matches the declared
`ACCELERATOR_BROWSER_LOCATION` origin and strips it on every cross-origin
request, enforced in code.

:::caution
The header keys to the declared `[location]` origin, so a `[location]` that
redirects to a different origin (an `http`→`https` upgrade, an apex→www hop, an
SSO bounce) loads the redirected page **unauthenticated** — its gated content is
captured as if logged out. Set `ACCELERATOR_BROWSER_LOCATION` to the canonical
post-redirect URL.
:::

## `scrub-secrets`

```bash
accelerator design scrub-secrets path/to/inventory.md
```

Refuses to let an artefact through when it repeats the value of a set
`ACCELERATOR_BROWSER_*` variable. The report names the *variable* and never
its value, so it is safe to print, log and commit.

`ACCELERATOR_BROWSER_AUTH_HEADER` holds a whole `Name: value` pair, so the
value half is checked separately — an artefact rendering only the bearer token
is caught, which the shell implementation missed.

A configured value is caught not only verbatim but base64-encoded (standard or
URL-safe, padded or not) and percent-encoded (either hex casing); any of those
reflowed across a line wrap; and, for a colon-free value, the leading
characters of a form long enough to survive head truncation. Case folding, hex,
partial percent-encoding, HTML/JSON escapes, nested encodings and head
truncation of a colon-bearing value (`AUTH_HEADER`, `LOGIN_URL`) are not
detected.

## `notify-downgrade`

```bash
accelerator design notify-downgrade --reason unsupported-platform
accelerator design notify-downgrade --from hybrid --to code --reason artifact-unavailable
```

Prints the notice for one of nine reasons: `unsupported-platform`,
`loader-unresolvable`, `glibc-too-old`, `runtime-libraries-missing`,
`artifact-unavailable`, `materialisation-in-progress`, `executor-ping-failed`,
`cache-unwritable` and `disk-floor-not-met`. `--from` and `--to` are accepted
for forward compatibility and do not affect the message. An unknown reason is
exit 2 and lists the whole vocabulary. The executor emits the same tokens in its
downgrade envelope, so a caller reads the reason from the executor and renders
it here.

## `audit-cue-phrases`

```bash
accelerator design audit-cue-phrases path/to/gaps.md
```

Checks every H2 section carrying prose for at least one canonical cue phrase —
*we need*, *users need*, *the system must*, or *implement* followed by a
capitalised word. A section holding only whitespace is skipped. Exit 1 names
every offending section; exit 2 means the file could not be read at all, so
there is nothing to revise.

The patterns come from `scripts/extract-work-items-cue-phrases.txt`, the same
file `extract-work-items` reads, and a test pins the two against each other.

## Runtime and cache

A `runtime` or `hybrid` crawl drives a bundled Playwright runtime: a **driver**
tree (the automation library and its own Node) and a **browser** tree (a
headless Chromium shell). Both are vendored — the release pipeline assembles
them from verified upstream inputs and publishes them under the project's
signing key — so a design crawl needs **no system Node** and no `npm install`.
The old `ensure-playwright.sh` bootstrap, its lockhash cache namespace and the
`Node >= 20` prerequisite are gone.

The bundled runtime needs macOS 13.5 or later; we recommend macOS 14 or later.
On Linux it needs glibc 2.28 or later and the `libatomic` library, which small
container images often lack. On Debian and Ubuntu, `apt-get install libatomic1`
installs it. Then restart Claude Code in a new terminal. Without the runtime, a
`hybrid` crawl reads only the source code, and a `runtime` crawl stops.

The runtime is materialised on demand and cached per plugin version. The
`accelerator cache` verbs manage it:

| Verb     | What it does                                                        |
|----------|--------------------------------------------------------------------|
| `ensure` | Materialise the named trees (`driver`, `browser`), fetching if cold |
| `verify` | Check a materialised tree against its sealed file table             |
| `repair` | Re-materialise a tree whose contents no longer verify               |
| `prune`  | Reclaim what no fresh claim protects. In a relocated root this covers single-file entries, trees of any artifact or platform, stale claims, orphan sidecars and locks, and crash residue. In the default root it covers unclaimed trees of the current artifacts. Prints how many entries it removed, and exits non-zero when a lock cannot be taken or a removal fails |

When the runtime cannot start, the executor downgrades to the code-only crawler
and names one of the reasons `notify-downgrade` renders.
`runtime-libraries-missing` and `glibc-too-old` are host properties: neither a
re-fetch nor `accelerator cache repair` fixes them. The executor remembers them
for the terminal session, so after you change the host, restart Claude Code in a
new terminal. After any other failed start the executor exits 1 with
`daemon-ended-at-start` or `daemon-start-timeout`, and its message names the log
that holds the cause.

### The browser hatch

`design.browser_path` points the runtime crawler at a browser executable you
already have, skipping the bundled browser entirely (the driver is still
materialised). It is a **consent key**: only you may choose the binary the
inventory skill executes, so the value is taken only from the environment or
from an untracked `.accelerator/config.local.md`. A value in the repo-tracked
`.accelerator/config.md` is refused with `E_CONSENT_KEY_TEAM_LEVEL`, and so is
one from a `config.local.md` that is tracked (`E_CONSENT_KEY_TRACKED`) or
whose tracking cannot be determined (`E_CONSENT_KEY_TRACKING_UNKNOWN`).

The value must be an **absolute path outside the repository**:

- a relative value, such as `./chromium` or a bare `chromium`, is refused with
  `E_EXECUTABLE_PATH_RELATIVE`, whatever it would resolve to;
- the path is followed through every symlink to its canonical target, and a
  target inside the config root, the current workspace or the main repository
  is refused with `E_EXECUTABLE_PATH_INSIDE_REPOSITORY`. So is a path that
  cannot be shown to lie outside them: a symlink chain longer than 40 hops, a
  `..` beneath a missing directory, or a repository one of whose roots could
  not be determined;
- the crawler launches the canonical target, not the path as written.

A refused value is never fatal. The executor prints each refusal as a
`warning:` line and crawls with the bundled browser.

`ACCELERATOR_DESIGN_BROWSER_PATH` overrides the personal value. It skips the
provenance checks, since whoever controls the environment is the user, but not
the path checks. When it supplies the browser, the executor prints
`notice: design.browser_path taken from ACCELERATOR_DESIGN_BROWSER_PATH: <path>`.
A refused environment value falls through to the personal value, with a
warning.

Each browser has its own daemon. When the admitted browser changes, the next
crawl spawns a daemon for it, and the previous browser's daemon exits on its
own idle timeout. Their state lives in per-browser slots beneath
`<paths.tmp>/inventory-design-playwright/`, which must not be symlinks; a
symlinked tmp base is fine. A slot can be deleted whenever no crawl is
running.

## Environment

| Variable                       | Effect                                                                                                                        |
|--------------------------------|--------------------------------------------------------------------------------------------------------------------------------|
| `ACCELERATOR_DESIGN_BIN`       | One-shot override pointing `accelerator design …` at a locally-built `accelerator-design` binary, bypassing the normal fetch-and-cache dispatch |
| `ACCELERATOR_CACHE_DIR`        | Where materialised runtime trees live. **Trust-relevant**: it must be a private, user-owned path and a **local filesystem** — `flock` is unreliable on NFS/SMB/FUSE, and an unresponsive network mount can block a cache hit in the kernel. A relocated root is pruned automatically on cold paths: a version idle for 14 days loses its entries and re-fetches, and `--older-than` below ~1.4 days can evict versions other sessions are using, though never the running one. `accelerator cache prune` runs the same prune, waiting for each lock, and removes unclaimed versions' launcher and sub-binary entries, verifier copies the running plugin no longer stages, unclaimed trees of any artifact or platform, stale claims, orphan sidecars and tree locks, and crash residue. It is pruned only when it is writable by its owner alone, or through the owner's private group, and no directory above it is writable by others without the sticky bit; a shared location such as `/var/cache/accelerator` works but is never pruned, so give each user `<shared>/$USER`. See [A relocated cache root](/accelerator/internals/#a-relocated-cache-root) |
| `ACCELERATOR_RELEASE_BASE_URL` | Mirror hatch for the release host the runtime is fetched from. The redirect allowlist is derived from this host, so a mirror must serve the bytes inline rather than 3xx-redirecting to another host |
| `ACCELERATOR_DESIGN_BROWSER_PATH` | Overrides the personal `design.browser_path`. It skips the provenance checks but not the path checks, and a refused value falls through to the personal value with a warning; see [The browser hatch](#the-browser-hatch) |

`ACCELERATOR_DESIGN_BIN` mirrors `ACCELERATOR_CORPUS_BIN` and
`ACCELERATOR_VCS_BIN` for the sub-binaries they name.

**Ephemeral environments.** CI agents, devcontainers and Codespaces have no
persistent cache, so the first `runtime` or `hybrid` design command of every
session materialises the runtime (a few hundred MB) or downgrades. Point
`ACCELERATOR_CACHE_DIR` at a mounted, cached path so that cost is paid once per
cache generation rather than once per session.
