import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
IMPLEMENT_PLAN = REPO_ROOT / "skills/planning/implement-plan/SKILL.md"
PLAN = "meta/plans/2026-12-10-PP-950-example.md"

INTRO = """## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.
"""

PHASES = """# Example plan

## Phase 1: Cache tokens

- [x] Tokens are cached
"""

ENTRY = """
### D1: Cache tokens for the life of the process

- **Decided in**: plan
- **Status**: active
- **Alternatives**: fetch a token for every request
- **Why**: the identity service limits token requests per minute.
- **Cost**: a revoked token stays usable until the process restarts.
- **Enforced at**: `src/auth/token_cache.rs` — `pub struct TokenCache {`
- **Pinned by**: `tests/token_cache.rs::a_cached_token_is_reused`
"""

SEVERAL_VALUES = """
### D1: Refresh a cached token five minutes before it expires

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - cache for the life of the process, as the plan chose
  - refresh on the first 401
- **Why**: workers outlive a token's one-hour life; a refresh on 401 would
  retry a request that may not be idempotent.
- **Enforced at**:
  - `src/auth/token_cache.rs` — `fn is_fresh(&self, now: Instant) -> bool`
  - `src/auth/client.rs` — `let token = self.cache.fresh_or_fetch(`
- **Pinned by**: none
"""

SUPERSEDED = """
### D1: Cache tokens for the life of the process

- **Decided in**: plan
- **Status**: superseded by D2
- **Why**: the identity service limits token requests per minute.
- **Enforced at**: `src/auth/token_cache.rs` — `pub struct TokenCache {`

### D2: Refresh a cached token five minutes before it expires

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D1
- **Why**: workers outlive a token's one-hour life.
- **Enforced at**: `src/auth/token_cache.rs` — `fn is_fresh(`
"""

QUOTED_FORMAT = """
## Phase 1: Teach the skill

````markdown
## Decision Log

Use exactly this shape:

```markdown
## Decision Log

### D7: A decision quoted as an example

- **Decided in**: plan
- **Status**: active
- **Why**: it is an example.
- **Enforced at**: `src/example.rs` — `fn example(`
```
````
"""


def plan(*parts):
    return "".join(parts)


def read(script, text, in_pull_request=True):
    return script("decision_log").decision_log(PLAN, text, in_pull_request)


def entries(script, text):
    return read(script, text)["entries"]


def write_plan(root, text):
    path = root / PLAN
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def run(script, root, monkeypatch):
    monkeypatch.chdir(root)
    return script("decision_log").main([PLAN, str(root / "ws")])


def written(root):
    return json.loads((root / "ws/data/decision-log.json").read_text())


def test_a_plan_without_a_decision_log_writes_nothing(
    tmp_path, script, monkeypatch, capsys
):
    write_plan(tmp_path, PHASES)

    status = run(script, tmp_path, monkeypatch)

    assert status == 0
    assert "no decision log" in capsys.readouterr().out
    assert not (tmp_path / "ws/data/decision-log.json").exists()


def test_a_stale_log_file_is_removed_when_the_plan_no_longer_keeps_one(
    tmp_path, script, monkeypatch
):
    write_plan(tmp_path, PHASES)
    stale = tmp_path / "ws/data/decision-log.json"
    stale.parent.mkdir(parents=True)
    stale.write_text("{}")

    run(script, tmp_path, monkeypatch)

    assert not stale.exists()


def test_a_log_heading_with_no_entries_is_an_empty_log_not_a_missing_one(
    tmp_path, script, monkeypatch
):
    write_plan(tmp_path, plan(PHASES, "\n", INTRO))

    run(script, tmp_path, monkeypatch)

    assert written(tmp_path)["entries"] == []


def test_each_field_of_an_entry_is_read(script):
    (entry,) = entries(script, plan(PHASES, "\n", INTRO, ENTRY))

    assert entry["id"] == "D1"
    assert entry["decision"] == "Cache tokens for the life of the process"
    assert entry["decidedIn"] == "plan"
    assert entry["status"] == "active"
    assert entry["supersededBy"] is None
    assert entry["supersedes"] == []
    assert entry["alternatives"] == ["fetch a token for every request"]
    assert entry["why"] == (
        "the identity service limits token requests per minute."
    )
    assert entry["cost"] == (
        "a revoked token stays usable until the process restarts."
    )
    assert entry["enforcedAt"] == [
        {"file": "src/auth/token_cache.rs", "anchor": "pub struct TokenCache {"}
    ]
    assert entry["pinnedBy"] == [
        "tests/token_cache.rs::a_cached_token_is_reused"
    ]


def test_a_field_of_several_values_is_read_from_its_nested_bullets(script):
    (entry,) = entries(script, plan(INTRO, SEVERAL_VALUES))

    assert entry["alternatives"] == [
        "cache for the life of the process, as the plan chose",
        "refresh on the first 401",
    ]
    assert entry["enforcedAt"] == [
        {
            "file": "src/auth/token_cache.rs",
            "anchor": "fn is_fresh(&self, now: Instant) -> bool",
        },
        {
            "file": "src/auth/client.rs",
            "anchor": "let token = self.cache.fresh_or_fetch(",
        },
    ]


def test_a_wrapped_value_continues_on_its_indented_lines(script):
    (entry,) = entries(script, plan(INTRO, SEVERAL_VALUES))

    assert entry["why"] == (
        "workers outlive a token's one-hour life; a refresh on 401 would "
        "retry a request that may not be idempotent."
    )


def test_a_superseded_entry_names_its_successor(script):
    first, second = entries(script, plan(INTRO, SUPERSEDED))

    assert first["status"] == "superseded"
    assert first["supersededBy"] == "D2"
    assert second["status"] == "active"
    assert second["supersedes"] == ["D1"]


def test_pinned_by_none_is_an_empty_list(script):
    (entry,) = entries(script, plan(INTRO, SEVERAL_VALUES))

    assert entry["pinnedBy"] == []


def test_an_anchor_holding_a_backtick_is_read_from_a_double_backtick_span(
    script,
):
    entry_text = ENTRY.replace(
        "`pub struct TokenCache {`", "`` let quoted = `x`; ``"
    )

    (entry,) = entries(script, plan(INTRO, entry_text))

    assert entry["enforcedAt"][0]["anchor"] == "let quoted = `x`;"


def test_a_double_hyphen_separates_a_path_from_its_anchor_too(script):
    entry_text = ENTRY.replace(" — `pub struct", " -- `pub struct")

    (entry,) = entries(script, plan(INTRO, entry_text))

    assert entry["enforcedAt"] == [
        {"file": "src/auth/token_cache.rs", "anchor": "pub struct TokenCache {"}
    ]


def test_an_anchor_on_a_comment_line_is_read_as_written(script):
    entry_text = ENTRY.replace(
        "`src/auth/token_cache.rs` — `pub struct TokenCache {`",
        "`tests/__init__.py` — `# Marks tests as a package`",
    )

    (entry,) = entries(script, plan(INTRO, entry_text))

    assert entry["enforcedAt"] == [
        {"file": "tests/__init__.py", "anchor": "# Marks tests as a package"}
    ]


def test_an_entry_spans_its_heading_to_its_last_non_blank_line(script):
    text = plan(PHASES, "\n", INTRO, SUPERSEDED, "\n\n")
    lines = text.splitlines()

    first, second = entries(script, text)

    heading = "### D2: Refresh a cached token five minutes before it expires"
    assert second["span"] == {
        "file": PLAN,
        "side": "new",
        "start": lines.index(heading) + 1,
        "end": len(text.rstrip().splitlines()),
        "anchor": heading,
    }
    assert lines[first["span"]["end"] - 1].startswith("- **Enforced at**")


def test_the_log_ends_at_the_next_second_level_heading(script):
    text = plan(INTRO, ENTRY, "\n## Appendix\n", SUPERSEDED)

    assert [e["id"] for e in entries(script, text)] == ["D1"]


def test_a_log_heading_inside_a_fenced_block_is_not_the_log(script):
    assert read(script, plan(PHASES, QUOTED_FORMAT)) is None


def test_the_last_log_heading_outside_fences_is_the_log(script):
    text = plan(PHASES, QUOTED_FORMAT, "\n", INTRO, ENTRY)

    assert [e["id"] for e in entries(script, text)] == ["D1"]


def test_the_head_copy_is_read_when_the_pull_request_changes_the_plan(
    tmp_path, script, monkeypatch
):
    write_plan(tmp_path, PHASES)
    head = tmp_path / "ws/head" / PLAN
    head.parent.mkdir(parents=True)
    head.write_text(plan(PHASES, "\n", INTRO, ENTRY))

    run(script, tmp_path, monkeypatch)

    log = written(tmp_path)
    assert log["plan"] == PLAN
    assert log["inPullRequest"] is True
    assert [e["id"] for e in log["entries"]] == ["D1"]


def test_the_working_tree_copy_is_read_when_the_pull_request_leaves_the_plan(
    tmp_path, script, monkeypatch
):
    write_plan(tmp_path, plan(PHASES, "\n", INTRO, ENTRY))

    run(script, tmp_path, monkeypatch)

    assert written(tmp_path)["inPullRequest"] is False


def test_problems_are_listed_and_the_entry_is_kept(
    tmp_path, script, monkeypatch, capsys
):
    no_anchor = ENTRY.replace("D1:", "D4:").replace(
        "- **Enforced at**: `src/auth/token_cache.rs` — "
        "`pub struct TokenCache {`\n",
        "",
    )
    meeting = ENTRY.replace("D1:", "D5:").replace(
        "**Decided in**: plan", "**Decided in**: meeting"
    )
    dangling = ENTRY.replace("D1:", "D6:").replace(
        "**Status**: active", "**Status**: superseded by D9"
    )
    duplicate = ENTRY.replace("D1:", "D3:")
    write_plan(
        tmp_path,
        plan(INTRO, no_anchor, meeting, dangling, duplicate, duplicate),
    )

    run(script, tmp_path, monkeypatch)

    log = written(tmp_path)
    assert [e["id"] for e in log["entries"]] == ["D4", "D5", "D6", "D3", "D3"]
    problems = log["problems"]
    assert "D4: no Enforced at" in problems
    assert any(p.startswith("D5:") and "meeting" in p for p in problems)
    assert any(p.startswith("D6:") and "D9" in p for p in problems)
    assert any(p.startswith("D3:") for p in problems)
    out = capsys.readouterr().out
    assert "5 entries, 4 active" in out
    assert "note: D4: no Enforced at" in out


def test_an_unreadable_plan_exits_2_naming_it(
    tmp_path, script, monkeypatch, capsys
):
    status = run(script, tmp_path, monkeypatch)

    assert status == 2
    assert PLAN in capsys.readouterr().err


def test_a_missing_argument_exits_2_with_the_usage(script, capsys):
    status = script("decision_log").main([PLAN])

    assert status == 2
    assert "Usage" in capsys.readouterr().err


FENCE = re.compile(r"^ *```(\w*)\n(.*?)^ *```", re.MULTILINE | re.DOTALL)


def test_implement_plans_own_example_is_read_without_problems(script):
    (example,) = [
        body
        for tag, body in FENCE.findall(IMPLEMENT_PLAN.read_text())
        if tag == "markdown" and "## Decision Log" in body
    ]

    log = read(script, example)

    first, second = log["entries"]
    assert (first["id"], first["status"], first["supersededBy"]) == (
        "D1",
        "superseded",
        "D2",
    )
    assert (second["id"], second["supersedes"]) == ("D2", ["D1"])
    assert len(second["enforcedAt"]) == 2
    assert log["problems"] == []
