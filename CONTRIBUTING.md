# Contributing

## Local development

To load the plugin from a local checkout:

```bash
claude --plugin-dir /path/to/accelerator
```

That loads the checkout's skills, but every `accelerator` command still
downloads and runs the released, verified binaries. To run your local
builds instead, build them, mark the checkout as a dev launcher, and name
each sub-binary you changed:

```bash
A=/path/to/accelerator
(cd "$A/cli" && cargo build --workspace --exclude accelerator-visualiser)
touch "$A/.accelerator-dev-launcher"
cd /path/to/project-under-test
ACCELERATOR_ALLOW_UNVERIFIED_LAUNCHER=1 \
ACCELERATOR_LAUNCHER_BIN="$A/cli/target/debug/accelerator" \
ACCELERATOR_RESEARCH_BIN="$A/cli/target/debug/accelerator-research" \
claude --plugin-dir "$A"
```

The marker and the first two variables swap in your launcher only; a dev
launcher still fetches each sub-binary for its own version. Each
`ACCELERATOR_<SUB>_BIN` (the subcommand upper-cased, `-` as `_`) points one
subcommand at its local build, so set one per sub-binary you changed, such
as `ACCELERATOR_CORPUS_BIN` or `ACCELERATOR_VCS_BIN`. Each dev-launcher exec
is logged to `.accelerator-unverified.log` in the cache directory (`bin/`
unless `ACCELERATOR_CACHE_DIR` is set); a sub-binary override is not logged
there, and shows only as an `info` trace under `ACCELERATOR_LOG=info`.

## Faster local builds on macOS

Two host settings should shorten a full `mise run` on macOS:

1. **Developer Tools exemption.** In System Settings › Privacy & Security ›
   Developer Tools, add your terminal app, your JetBrains IDE, and tmux or
   zellij if you use them. Restart each one; the exemption takes effect only
   after a restart. macOS attributes each process to the app responsible for
   it, so the exemption covers everything a listed app launches. It should
   help because XProtect scans each newly linked or copied binary on its first
   launch, serially, at about 100–300 ms each, and a coverage run relinks
   hundreds of test binaries.
2. **IDE exclusions.** Mark `cli/target`,
   `cli/visualiser/frontend/node_modules` and `docs-site/node_modules` as
   Excluded in the IDE. RustRover excludes `target` automatically only for an
   attached Cargo project. They should help because the IDE otherwise indexes
   everything the build writes. On a warm no-op run, which writes little,
   they cut the IDE's own CPU time but not the run's wall-clock (see
   [Measured effect](#measured-effect)).

Each has a cost or a limit:

- **Security.** XProtect no longer scans anything an exempted app launches,
  including binaries the build downloads or links.
- **File watching.** An exclusion stops indexing, not file watching.
  `fsnotifier` watches all of `/` on macOS and the IDE filters its events
  itself
  ([IJPL-2175](https://youtrack.jetbrains.com/issue/IJPL-2175)).

### Measured effect

Measured with `measure:build` on `engywook`, the reference host, an Apple
M4 Max on macOS 26.3, at commit `f693fb1e`: three warm no-op runs of
`mise run` per condition, each a full `mise run` repeated with nothing
changed. A warm no-op run relinks almost nothing, so these figures leave
out the scanning of freshly linked binaries that a code change brings.

Each row is the change from one condition to the next: the earlier median,
the later median, the difference, and the later over the earlier as a
ratio. For `wall-clock` the median is the time of the whole run. For each
process it is the median CPU-seconds, a lower bound, since one-second
sampling misses short-lived processes: `syspolicyd` and `XprotectService`
are macOS's security scanning, `ide` is the IDE's own processes, and
`fsnotifier` is its file watcher. A change is within noise when the later
median falls inside the earlier condition's range over its three runs.

The Developer Tools exemption shortened the run's wall-clock. The IDE
exclusions, added after it, cut the IDE's own CPU time but left the
wall-clock within noise.

| Step | Subject | Change |
| --- | --- | --- |
| none → devtools | wall-clock | 361.1 s → 189.6 s, -171.5 s (×0.525) |
| none → devtools | syspolicyd | 842.4 s → 1.7 s, -840.8 s (×0.002) |
| none → devtools | XprotectService | 63.7 s → 0.0 s, -63.7 s (×0.000) |
| none → devtools | ide | 139.6 s → 167.0 s, +27.5 s (×1.197) |
| none → devtools | fsnotifier | 0.7 s → 0.6 s, -0.0 s (×0.956) |
| devtools → devtools+ide-exclusion | wall-clock | 189.6 s → 188.9 s, -0.7 s (×0.996) not distinguishable from noise on the reference host |
| devtools → devtools+ide-exclusion | syspolicyd | 1.7 s → 1.4 s, -0.2 s (×0.850) |
| devtools → devtools+ide-exclusion | XprotectService | 0.0 s → 0.0 s, +0.0 s from idle not distinguishable from noise on the reference host |
| devtools → devtools+ide-exclusion | ide | 167.0 s → 93.2 s, -73.9 s (×0.558) |
| devtools → devtools+ide-exclusion | fsnotifier | 0.6 s → 0.7 s, +0.0 s (×1.046) |

The second step is the IDE exclusion's effect on top of the exemption. The
ratios should carry over to other Macs, but the absolute seconds will not.

The records:

- `none`: `meta/measurements/build_2026-12-16T105042Z_engywook_warm-no-op_none.json`
- `devtools`: `meta/measurements/build_2026-12-16T130914Z_engywook_warm-no-op_devtools.json`
- `devtools+ide-exclusion`: `meta/measurements/build_2026-12-16T142637Z_engywook_warm-no-op_devtools+ide-exclusion.json`

To measure another Mac, run
`mise run measure:build -- --host-settings <label> --runs 3` under each
condition, in the order `none`, `devtools`, `devtools+ide-exclusion`.
Reboot after each settings change. For `none` and `devtools`, detach `cli/`
as a Cargo project, or turn off automatic exclusion, so that `cli/target` is
indexed. Then compare each step with
`mise run measure:compare-builds -- <previous> <current>`, passing each
session's `.accelerator-measure/build/<run id>/record.json`. The rest of
the procedure is in `tasks/README.md`'s
[measure namespace](tasks/README.md#the-measure-namespace), in the list
near the end of that section that begins "Taking a baseline or condition
record".

## Linting, formatting, and type-checking

Enforcement is **CI-only** — there are no pre-commit hooks. So before you push:

```sh
mise run fix     # apply every formatter + safe lint fix (mechanical only)
mise run check   # the exact set of checks CI runs — must exit 0
```

`mise run check` runs the four per-component aggregates, each folding that
component's format + lint (+ type-check where applicable):

| Component      | Aggregate             | Tools                          |
| -------------- | --------------------- | ------------------------------ |
| `frontend`     | `frontend:check`      | Biome (format + lint), tsc     |
| `server`       | `server:check`        | rustfmt, clippy                |
| `build-system` | `build-system:check`  | ruff (format + lint), pyrefly  |
| `scripts`      | `scripts:check`       | shfmt, ShellCheck, bashisms    |

(`build-system` is the repo-root Python automation toolchain — the `tasks/`
invoke package and its tests — not the `build:*` artifact namespace.)

### Fixing one component

There is **no `<component>:fix` roll-up**. To clean up a single component, run
its family fix tasks directly:

```sh
mise run format:frontend:fix && mise run lint:frontend:fix
```

…and likewise `format:server:fix`, `format:build-system:fix`,
`format:scripts:fix` and their `lint:…:fix` siblings. Shell has **no
autofixer** — `shfmt` reformats, but ShellCheck findings are fixed by hand or
with a justified `# shellcheck disable=`/`source=` directive, so `scripts` is
absent from the top-level `lint:fix`; run `mise run scripts:check` to see what
remains.

Type-checks (`types:check`, `tsc -b --noEmit` + `pyrefly`) are **not** auto-fixable
and are not part of `fix` — `mise run check` (or `mise run default`) runs them.

Run `mise tasks` for the full per-component leaf list.
