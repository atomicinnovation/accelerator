import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "build_cost.py"
OPUS = "claude-opus-5-5"


def turn_line(at, message_id, model=OPUS, usage=None, spawns=()):
    usage = usage or {}
    return {
        "type": "assistant",
        "timestamp": at,
        "message": {
            "id": message_id,
            "model": model,
            "usage": {
                "input_tokens": usage.get("input", 0),
                "cache_creation_input_tokens": usage.get("cache_write", 0),
                "cache_read_input_tokens": usage.get("cache_read", 0),
                "output_tokens": usage.get("output", 0),
            },
            "content": [
                {
                    "type": "tool_use",
                    "id": tool_use_id,
                    "name": "Agent",
                    "input": {"description": description},
                }
                for tool_use_id, description in spawns
            ],
        },
    }


def write_transcript(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


def write_agent(session, agent_id, description, tool_use_id, lines):
    subagents = session.with_suffix("") / "subagents"
    write_transcript(subagents / f"agent-{agent_id}.jsonl", lines)
    (subagents / f"agent-{agent_id}.meta.json").write_text(
        json.dumps({"description": description, "toolUseId": tool_use_id})
    )


@pytest.fixture
def cost(script):
    return script("build_cost")


@pytest.fixture
def session(tmp_path):
    main = write_transcript(
        tmp_path / "session.jsonl",
        [
            turn_line(
                "2026-11-23T17:30:00.000Z",
                "m1",
                usage={"input": 10, "cache_read": 1_000, "output": 100},
                spawns=[
                    ("t-design", "Design pass for PR 258"),
                    ("t-a", "Reading pass A: pacing"),
                ],
            ),
            turn_line(
                "2026-11-23T18:00:00.000Z",
                "m2",
                usage={"input": 10, "cache_read": 3_000, "output": 100},
            ),
        ],
    )
    write_agent(
        main,
        "design",
        "Design pass for PR 258",
        "t-design",
        [turn_line("2026-11-23T17:31:00.000Z", "d1", usage={"output": 10})],
    )
    write_agent(
        main,
        "a",
        "Reading pass A: pacing",
        "t-a",
        [turn_line("2026-11-23T17:32:00.000Z", "a1", usage={"output": 10})],
    )
    return main


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def test_usage_is_counted_once_per_api_message_however_many_lines_repeat_it(
    cost, tmp_path
):
    transcript = write_transcript(
        tmp_path / "session.jsonl",
        [
            turn_line("2026-11-23T17:30:00Z", "m1", usage={"output": 40}),
            turn_line(
                "2026-11-23T17:30:01Z",
                "m1",
                usage={"cache_read": 500, "output": 40},
            ),
        ],
    )

    turns = cost.turns_in(transcript, cost.Window())

    assert turns == (cost.Turn(OPUS, 0, 0, 500, 40),)


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\x85"])
def test_a_line_separator_inside_a_messages_text_does_not_split_its_line(
    cost, tmp_path, separator
):
    line = turn_line("2026-11-23T17:30:00Z", "m1", usage={"output": 40})
    line["message"]["content"] = [
        {"type": "text", "text": f"before{separator}after"}
    ]
    transcript = tmp_path / "session.jsonl"
    transcript.write_text(
        json.dumps(line, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    turns = cost.turns_in(transcript, cost.Window())

    assert [turn.output for turn in turns] == [40]


def test_a_turns_context_is_its_input_cache_writes_and_cache_reads(cost):
    assert cost.Turn(OPUS, 3, 20, 400, 5_000).context == 423


@pytest.mark.parametrize(
    ("model", "dollars"),
    [
        ("claude-opus-5-5", 110.25),
        ("claude-fable-5-2", 110.25),
        ("claude-sonnet-4-5", 22.05),
        ("claude-haiku-4-5", 7.35),
    ],
)
def test_each_model_is_priced_by_its_class(cost, model, dollars):
    million = 1_000_000

    turn = cost.Turn(model, million, million, million, million)

    assert turn.dollars() == pytest.approx(dollars)


def test_a_model_with_no_price_class_cannot_be_priced(cost):
    with pytest.raises(cost.UnpricedModelError, match="claude-unknown-1"):
        cost.Turn("claude-unknown-1", 1, 0, 0, 0).dollars()


def test_a_subagents_role_comes_from_its_description(cost, tmp_path):
    main = write_transcript(
        tmp_path / "session.jsonl",
        [turn_line("2026-11-23T17:30:00Z", "m1")],
    )
    for agent_id, description in [
        ("design", "Design pass for PR 258"),
        ("tests", "Tests pass B"),
        ("reading", "Reading pass A: pacing"),
    ]:
        write_agent(
            main,
            agent_id,
            description,
            f"t-{agent_id}",
            [turn_line("2026-11-23T17:31:00Z", f"{agent_id}-1")],
        )

    agents = cost.agents_of(main, cost.Window())

    assert [(each.name, each.role, each.pass_id) for each in agents] == [
        ("main session", "orchestration", None),
        ("Design pass for PR 258", "design", None),
        ("Reading pass A: pacing", "reading", "a"),
        ("Tests pass B", "tests", "b"),
    ]


def write_workspace(root, diff, files_by_pass, bundles=None):
    (root / "data").mkdir(parents=True)
    (root / "content").mkdir()
    (root / "briefs").mkdir()
    (root / "data/diff.json").write_text(json.dumps(diff))
    for pass_id, paths in files_by_pass.items():
        (root / f"content/files-{pass_id}.json").write_text(
            json.dumps([{"path": path} for path in paths])
        )
    for pass_id, changed_lines in (bundles or {}).items():
        (root / f"briefs/bundle-{pass_id}.json").write_text(
            json.dumps({"pass": pass_id, "changedLines": changed_lines})
        )
    return root


DIFF = {
    "src/a.rs": {"add": 30, "del": 10},
    "src/b.rs": {"add": 5, "del": 0},
    "src/c.rs": {"add": 7, "del": 3},
}


def test_a_pass_changed_lines_come_from_its_files_summary(cost, tmp_path):
    workspace = write_workspace(tmp_path, DIFF, {"a": ["src/a.rs", "src/b.rs"]})

    assert cost.changed_lines_of(workspace, "a") == 45


def test_a_pass_bundle_manifest_wins_over_its_files_summary(cost, tmp_path):
    workspace = write_workspace(
        tmp_path, DIFF, {"a": ["src/a.rs"]}, bundles={"a": 1_234}
    )

    assert cost.changed_lines_of(workspace, "a") == 1_234


def test_a_pass_with_neither_has_no_changed_lines(cost, tmp_path):
    workspace = write_workspace(tmp_path, DIFF, {"a": ["src/a.rs"]})

    assert cost.changed_lines_of(workspace, "b") is None


def test_the_cost_per_thousand_changed_lines_is_dollars_over_thousands(cost):
    agent = cost.Agent(
        "Reading pass A",
        "reading",
        "a",
        (cost.Turn(OPUS, 0, 0, 0, 100_000),),
    )

    summary = agent.summary(changed_lines=2_500)

    assert summary["dollars"] == pytest.approx(7.5)
    assert summary["changedLines"] == 2_500
    assert summary["dollarsPerThousandLines"] == pytest.approx(3.0)


def test_a_pass_with_unknown_lines_has_no_cost_per_thousand(cost):
    agent = cost.Agent("Design pass", "design", None, ())

    summary = agent.summary(changed_lines=None)

    assert summary["changedLines"] is None
    assert summary["dollarsPerThousandLines"] is None


def test_a_summary_gives_turns_and_mean_and_peak_context(cost):
    agent = cost.Agent(
        "main session",
        "orchestration",
        None,
        (
            cost.Turn(OPUS, 0, 100, 900, 1),
            cost.Turn(OPUS, 0, 0, 3_000, 2),
        ),
    )

    summary = agent.summary(changed_lines=None)

    assert summary["turns"] == 2
    assert summary["meanContext"] == 2_000
    assert summary["peakContext"] == 3_000
    assert summary["cacheRead"] == 3_900
    assert summary["cacheWrite"] == 100
    assert summary["output"] == 3


def test_a_window_keeps_only_the_main_session_messages_inside_it(cost, session):
    window = cost.Window(until=at("2026-11-23T17:45:00"))

    main, *_ = cost.agents_of(session, window)

    assert [each.cache_read for each in main.turns] == [1_000]


def test_a_window_keeps_only_the_subagents_spawned_inside_it(cost, session):
    window = cost.Window(since=at("2026-11-23T17:45:00"))

    agents = cost.agents_of(session, window)

    assert [each.name for each in agents] == ["main session"]


def test_the_report_totals_each_role_and_the_whole_build(cost, session):
    figures = cost.report(cost.agents_of(session, cost.Window()), None)

    assert [row["name"] for row in figures["agents"]] == [
        "main session",
        "Design pass for PR 258",
        "Reading pass A: pacing",
    ]
    assert figures["roles"]["orchestration"]["turns"] == 2
    assert figures["roles"]["reading"]["agents"] == 1
    assert figures["total"]["turns"] == 4
    assert figures["total"]["dollars"] == pytest.approx(
        sum(row["dollars"] for row in figures["agents"])
    )


def test_a_roles_cost_per_thousand_lines_counts_passes_whose_lines_are_known(
    cost, session, tmp_path
):
    workspace = write_workspace(
        tmp_path / "workspace", DIFF, {"a": ["src/a.rs"]}
    )

    figures = cost.report(cost.agents_of(session, cost.Window()), workspace)

    reading = figures["roles"]["reading"]
    assert reading["changedLines"] == 40
    assert reading["dollarsPerThousandLines"] == pytest.approx(
        reading["dollars"] / 0.04
    )
    assert figures["roles"]["design"]["dollarsPerThousandLines"] is None
    assert figures["total"]["changedLines"] == 55


def run(*arguments):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, arguments)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_report_is_markdown_by_default_and_the_same_figures_as_json(
    session,
):
    markdown = run(session)
    as_json = run(session, "--json")

    figures = json.loads(as_json.stdout)
    assert markdown.returncode == 0, markdown.stderr
    assert as_json.returncode == 0, as_json.stderr
    assert markdown.stdout.startswith("# Build cost")
    assert "| Reading pass A: pacing | reading |" in markdown.stdout
    assert f"${figures['total']['dollars']:,.2f}" in markdown.stdout


def test_the_command_line_takes_a_window(session):
    windowed = run(session, "--json", "--until", "2026-11-23T17:45:00Z")

    figures = json.loads(windowed.stdout)
    assert figures["roles"]["orchestration"]["turns"] == 1


def test_a_transcript_that_cannot_be_read_is_named_and_the_script_exits_2(
    tmp_path,
):
    broken = tmp_path / "broken.jsonl"
    broken.write_text('{"type": "assistant"\n')

    result = run(broken)

    assert result.returncode == 2
    assert str(broken) in result.stderr


def test_a_missing_transcript_is_named_and_the_script_exits_2(tmp_path):
    missing = tmp_path / "missing.jsonl"

    result = run(missing)

    assert result.returncode == 2
    assert str(missing) in result.stderr
