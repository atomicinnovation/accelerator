# Build system

- pyrefly and ruff are version-pinned **exactly** in `pyproject.toml` because
  their rule sets are version-sensitive. Shared helpers live in `tasks/shared/`.
- Release/version logic enforces **version coherence**: `plugin.json`, the
  `cli/` workspace `Cargo.toml`, and any version-pinned member manifest must
  agree. `cli/Cargo.lock` counts too — it carries a copy of the version per
  workspace member, so `version.write` syncs it via `cargo metadata` (the
  minimal update, never `generate-lockfile`). Clippy runs `--locked`, so drift
  there surfaces as an unrelated-looking Rust failure;
  `tests/unit/tasks/test_version.py` guards it by name instead.
- Registering a new dispatched sub-binary is a fourteen-point surface — see
  `tasks/README.md#registering-a-dispatched-sub-binary` before adding one.
  Registering a plain library crate is a smaller surface — see
  `tasks/README.md#registering-a-library-crate`. Adding a subcommand to an
  existing sub-binary is smaller still — see
  `tasks/README.md#adding-a-subcommand-to-an-existing-sub-binary`. Adding a
  shared VCS fixture family has its own checklist — see
  `tasks/README.md#registering-a-shared-fixture-family`.
- Every compiling cargo call goes through `run_cargo` in
  `tasks/shared/cargo.py` — see `tasks/README.md#compiling-cargo-calls`.
  The dev builds alone wrap it in
  `run_cargo_retrying_an_unexecutable_build_script`, which retries once
  on a build script the kernel would not execute.
- Every command run through invoke goes through the task's `context`, whose
  runner, `WholeCharacterRunner` in `tasks/shared/streamed_output.py`
  registered on `tasks.ns`, never splits a character of the command's output.
  Code in `tasks/` never builds its own `Context` or calls `invoke.run`,
  which would run on invoke's stock runner. Direct `subprocess` use stays
  allowed: it does not decode each read on its own. Collection-level
  configuration has invoke's lowest precedence, so a personal invoke config
  that sets `runners` overrides it.
