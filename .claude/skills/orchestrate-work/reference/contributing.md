# Contributing to these skills

- **Permission rules match the command as the body runs it.** An
  `allowed-tools` rule grants only the exact command form a SKILL.md body
  tells the model to run. A body that runs `${CLAUDE_SKILL_DIR}/scripts/now.py`
  directly is covered by `Bash(${CLAUDE_SKILL_DIR}/scripts/*)`; a body that
  runs `python3 ${CLAUDE_SKILL_DIR}/scripts/now.py` is not. Keep the scripts
  executable and call them directly. The `${CLAUDE_SKILL_DIR}/../<sibling>/`
  form grants a sibling skill's scripts the same way.
- **One vocabulary.** Use the terms in `glossary.md`; add a term there
  before using it anywhere else.
- **Scripts** are Python 3 standard library, compatible with Python 3.9
  (each scripted skill's `ruff.toml` holds them to it), written test-first.
  Run their tests with `uv run pytest .claude/skills/<skill>/tests`.
