import hashlib
import json
import re
import subprocess
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "build_cost.py"
BASELINES = SCRIPT.parent.parent / "evals" / "baselines" / "build-cost"
OPUS = "claude-opus-5-5"


def turn_line(at, message_id, model=OPUS, usage=None, spawns=()):
    usage = usage or {}
    five_minutes = usage.get("cache_write_five_minutes", 0)
    one_hour = usage.get("cache_write_one_hour", 0)
    return {
        "type": "assistant",
        "timestamp": at,
        "message": {
            "id": message_id,
            "model": model,
            "usage": {
                "input_tokens": usage.get("input", 0),
                "cache_creation_input_tokens": five_minutes + one_hour,
                "cache_creation": {
                    "ephemeral_5m_input_tokens": five_minutes,
                    "ephemeral_1h_input_tokens": one_hour,
                },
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
            turn_line(
                "2026-11-23T17:30:00Z",
                "m1",
                usage={
                    "cache_write_five_minutes": 7,
                    "cache_write_one_hour": 11,
                    "output": 40,
                },
            ),
            turn_line(
                "2026-11-23T17:30:01Z",
                "m1",
                usage={
                    "cache_write_five_minutes": 7,
                    "cache_write_one_hour": 11,
                    "cache_read": 500,
                    "output": 40,
                },
            ),
        ],
    )

    turns = cost.turns_in(transcript, cost.Window())

    assert turns == (cost.Turn(OPUS, 0, 7, 11, 500, 40),)


def test_a_message_claude_code_wrote_itself_is_not_a_turn(cost, tmp_path):
    transcript = write_transcript(
        tmp_path / "session.jsonl",
        [
            turn_line("2026-11-23T17:30:00Z", "m1", usage={"output": 40}),
            turn_line("2026-11-23T17:30:01Z", "m2", model="<synthetic>"),
        ],
    )

    turns = cost.turns_in(transcript, cost.Window())

    assert [turn.model for turn in turns] == [OPUS]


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
    assert cost.Turn(OPUS, 3, 20, 100, 400, 5_000).context == 523


TOKEN_KINDS = (
    "input",
    "cache_write_five_minutes",
    "cache_write_one_hour",
    "cache_read",
    "output",
)
HUNDRED_THOUSAND = 100_000
LIST_PRICES = {
    ("claude-fable-5-2", "claude-mythos-5-2"): (8, 10, 16, 0.20, 40),
    ("claude-fable-5-1", "claude-mythos-5-1"): (10, 12.50, 20, 0.25, 50),
    ("claude-fable-5", "claude-mythos-5"): (10, 12.50, 20, 1, 50),
    ("claude-opus-5-6", "claude-opus-5-5"): (4, 5, 8, 0.20, 20),
    (
        "claude-opus-5",
        "claude-opus-4-8",
        "claude-opus-4-7",
        "claude-opus-4-6",
        "claude-opus-4-5",
        "claude-opus-4-5-20251101",
    ): (5, 6.25, 10, 0.50, 25),
    ("claude-sonnet-5-6", "claude-sonnet-5-5"): (2, 2.50, 4, 0.10, 10),
    ("claude-sonnet-5",): (2, 2.50, 4, 0.20, 10),
    ("claude-sonnet-4-6",): (3, 3.75, 6, 0.30, 15),
    ("claude-haiku-5-5",): (0.10, 0.125, 0.20, 0.01, 0.50),
    ("claude-haiku-4-5", "claude-haiku-4-5-20251001"): (1, 1.25, 2, 0.10, 5),
}


def turn_with(cost, model, **tokens):
    return cost.Turn(model, *(tokens.get(kind, 0) for kind in TOKEN_KINDS))


@pytest.mark.parametrize(
    ("model", "kind", "dollars"),
    [
        (model, kind, dollars)
        for models, prices in LIST_PRICES.items()
        for model in models
        for kind, dollars in zip(TOKEN_KINDS, prices, strict=True)
    ],
)
def test_100_000_tokens_of_one_kind_cost_a_tenth_of_the_price_per_million(
    cost, model, kind, dollars
):
    turn = turn_with(cost, model, **{kind: HUNDRED_THOUSAND})

    assert turn.dollars() == pytest.approx(dollars / 10)


DIGEST_OF_PRICES_READ_ON = {"2026-12-30": "38e445505b11"}


def digest_of_prices(cost):
    prices = [
        {model: asdict(price) for model, price in by_model.items()}
        for by_model in (cost.PRICES, cost.LONG_PROMPT_PRICES)
    ]
    return hashlib.sha256(
        json.dumps([*prices, cost.LONG_PROMPT_TOKENS], sort_keys=True).encode()
    ).hexdigest()[:12]


def test_each_price_date_stands_for_one_set_of_prices(cost):
    known = DIGEST_OF_PRICES_READ_ON.get(cost.PRICES_READ_ON)

    assert known == digest_of_prices(cost), (
        "the prices are not the ones read on PRICES_READ_ON: set it to the "
        "day the whole price list was read, and add that day's digest to "
        "DIGEST_OF_PRICES_READ_ON without changing an earlier one"
    )


@pytest.mark.parametrize(
    ("cache_read", "dollars"), [(40_000, 0.0104), (40_001, 0.05200005)]
)
def test_haiku_5_5_costs_more_once_its_context_passes_100_000_tokens(
    cost, cache_read, dollars
):
    turn = turn_with(
        cost,
        "claude-haiku-5-5",
        input=10_000,
        cache_write_five_minutes=20_000,
        cache_write_one_hour=30_000,
        cache_read=cache_read,
        output=1_000,
    )

    assert turn.dollars() == pytest.approx(dollars, rel=1e-9)


def test_a_real_passes_tokens_cost_what_claude_code_reported(cost):
    turn = cost.Turn("claude-opus-5-5", 68, 0, 249_651, 4_870_216, 115_218)

    assert round(turn.dollars(), 4) == 5.2759


@pytest.mark.parametrize(
    "model",
    [
        "claude-unknown-1",
        "claude-opus-5-60",
        "claude-opus-9",
        "claude-sonnet-4-5",
        "anthropic.claude-opus-5-6",
    ],
)
def test_a_model_with_no_list_price_cannot_be_priced(cost, model):
    with pytest.raises(cost.UnpricedModelError, match=re.escape(model)):
        turn_with(cost, model, input=1).dollars()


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
        (cost.Turn(OPUS, 0, 0, 0, 0, 100_000),),
    )

    summary = agent.summary(changed_lines=2_500)

    assert summary["dollars"] == pytest.approx(2.0)
    assert summary["changedLines"] == 2_500
    assert summary["dollarsPerThousandLines"] == pytest.approx(0.8)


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
            cost.Turn(OPUS, 0, 60, 40, 900, 1),
            cost.Turn(OPUS, 0, 0, 0, 3_000, 2),
        ),
    )

    summary = agent.summary(changed_lines=None)

    assert summary["turns"] == 2
    assert summary["meanContext"] == 2_000
    assert summary["peakContext"] == 3_000
    assert summary["cacheRead"] == 3_900
    assert summary["cacheWrite"] == 100
    assert summary["cacheWriteFiveMinutes"] == 60
    assert summary["cacheWriteOneHour"] == 40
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


def test_a_transcript_that_is_not_utf_8_is_named_and_the_script_exits_2(
    tmp_path,
):
    broken = tmp_path / "broken.jsonl"
    broken.write_bytes(b'{"type": "user", "text": "\xff"}\n')

    result = run(broken)

    assert result.returncode == 2
    assert f"cannot read {broken}: it is not valid UTF-8" in result.stderr


def test_a_missing_transcript_is_named_and_the_script_exits_2(tmp_path):
    missing = tmp_path / "missing.jsonl"

    result = run(missing)

    assert result.returncode == 2
    assert str(missing) in result.stderr


def test_a_model_with_no_list_price_is_named_and_the_script_exits_2(tmp_path):
    session = write_transcript(
        tmp_path / "session.jsonl",
        [turn_line("2026-11-23T17:30:00Z", "m1", model="claude-opus-5-60")],
    )

    result = run(session)

    assert result.returncode == 2
    assert "claude-opus-5-60" in result.stderr
    assert "set PRICES_READ_ON" in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize(
    ("lifetimes", "described"),
    [
        (None, ("0 five-minute", "0 one-hour")),
        (
            {"ephemeral_5m_input_tokens": 7, "ephemeral_1h_input_tokens": 4},
            ("7 five-minute", "4 one-hour"),
        ),
        (
            {"ephemeral_5m_input_tokens": 7, "ephemeral_1h_input_tokens": 18},
            ("7 five-minute", "18 one-hour"),
        ),
    ],
)
def test_cache_writes_of_unknown_lifetime_are_named_and_the_script_exits_2(
    tmp_path, lifetimes, described
):
    line = turn_line(
        "2026-11-23T17:30:00Z", "m1", usage={"cache_write_one_hour": 18}
    )
    line["message"]["usage"]["cache_creation"] = lifetimes
    session = write_transcript(tmp_path / "session.jsonl", [line])

    result = run(session)

    assert result.returncode == 2
    assert result.stdout == ""
    for part in (str(session), "message m1", "18 cache-write", *described):
        assert part in result.stderr


def test_a_message_without_cache_writes_needs_no_lifetimes(cost, tmp_path):
    line = turn_line("2026-11-23T17:30:00Z", "m1", usage={"output": 40})
    del line["message"]["usage"]["cache_creation"]
    transcript = write_transcript(tmp_path / "session.jsonl", [line])

    turns = cost.turns_in(transcript, cost.Window())

    assert turns == (cost.Turn(OPUS, 0, 0, 0, 0, 40),)


def test_a_report_gives_the_date_and_source_of_its_prices(cost, session):
    markdown = run(session)
    as_json = run(session, "--json")

    assert json.loads(as_json.stdout)["prices"] == {
        "readOn": cost.PRICES_READ_ON,
        "source": cost.PRICES_SOURCE,
    }
    assert cost.PRICES_READ_ON in markdown.stdout
    assert cost.PRICES_SOURCE in markdown.stdout


def test_a_markdown_report_names_the_charges_that_are_not_counted(session):
    result = run(session)

    assert (
        "Fast mode, US-only inference and web searches are not counted"
        in result.stdout
    )


def test_two_reports_the_script_makes_have_comparable_prices(
    cost, script, session
):
    compare = script("compare_passes")
    figures = cost.report(cost.agents_of(session, cost.Window()), None)
    older = {
        **figures,
        "prices": {**figures["prices"], "readOn": "2026-12-06"},
    }

    compare.require_the_same_prices(figures, figures)
    with pytest.raises(compare.IncomparablePricesError):
        compare.require_the_same_prices(figures, older)


def test_the_help_names_the_charges_that_are_not_counted(monkeypatch):
    monkeypatch.setenv("COLUMNS", "1000")

    result = run("--help")

    assert (
        "Fast mode, US-only inference and web searches are not counted"
        in result.stdout
    )


BUILDS = json.loads((BASELINES / "baseline.json").read_text())["builds"]
REBUILD = json.loads((BASELINES / "pr-258-rebuild.json").read_text())
SAVED_REPORTS = {
    **BUILDS,
    "rebuild treatment": REBUILD["treatment"],
    "rebuild control": REBUILD["control"],
}
each_saved_report = pytest.mark.parametrize(
    "saved", SAVED_REPORTS.values(), ids=SAVED_REPORTS
)


def dollars_of_saved_tokens(cost, saved):
    return cost.Turn(
        model=saved["model"],
        input=saved["input"],
        cache_write_five_minutes=saved["cacheWriteFiveMinutes"],
        cache_write_one_hour=saved["cacheWriteOneHour"],
        cache_read=saved["cacheRead"],
        output=saved["output"],
    ).dollars()


def rate_of(saved):
    return (
        saved["dollars"] / saved["changedLines"] * 1_000
        if saved["changedLines"]
        else None
    )


@each_saved_report
def test_a_saved_report_is_at_the_scripts_prices(cost, saved):
    assert saved["prices"] == {
        "readOn": cost.PRICES_READ_ON,
        "source": cost.PRICES_SOURCE,
    }


@each_saved_report
def test_each_saved_agent_costs_what_its_saved_tokens_cost(cost, saved):
    for agent in saved["agents"]:
        expected = dollars_of_saved_tokens(cost, agent) if agent["turns"] else 0
        assert agent["dollars"] == pytest.approx(expected), agent["name"]
        assert agent["dollarsPerThousandLines"] == pytest.approx(rate_of(agent))


@each_saved_report
def test_saved_roles_and_totals_add_up_their_agents(saved):
    for role, tallied in saved["roles"].items():
        agents = [each for each in saved["agents"] if each["role"] == role]
        measured = [each for each in agents if each["changedLines"]]
        assert_adds_up(tallied, agents)
        assert tallied["dollarsPerThousandLines"] == pytest.approx(
            rate_of(
                {
                    "dollars": sum(each["dollars"] for each in measured),
                    "changedLines": tallied["changedLines"],
                }
            )
        )
    assert_adds_up(saved["total"], saved["agents"])
    assert saved["total"]["dollarsPerThousandLines"] == pytest.approx(
        rate_of(saved["total"])
    )


def assert_adds_up(tallied, agents):
    assert tallied["dollars"] == pytest.approx(
        sum(each["dollars"] for each in agents)
    )
    for count in (
        "turns",
        "input",
        "output",
        "cacheRead",
        "cacheWrite",
        "cacheWriteFiveMinutes",
        "cacheWriteOneHour",
    ):
        assert tallied[count] == sum(each[count] for each in agents), count


@pytest.mark.parametrize("build", BUILDS)
def test_past_builds_cached_for_an_hour_in_the_main_session_alone(build):
    for agent in BUILDS[build]["agents"]:
        unused = (
            "cacheWriteFiveMinutes"
            if agent["role"] == "orchestration"
            else "cacheWriteOneHour"
        )
        assert agent[unused] == 0, agent["name"]
        assert_lifetimes_cover_every_cache_write(agent)


@pytest.mark.parametrize("side", ["treatment", "control"])
def test_every_pass_of_the_rebuild_cached_for_an_hour(side):
    for agent in REBUILD[side]["agents"]:
        assert agent["cacheWriteFiveMinutes"] == 0, agent["name"]
        assert_lifetimes_cover_every_cache_write(agent)


def assert_lifetimes_cover_every_cache_write(agent):
    lifetimes = agent["cacheWriteFiveMinutes"] + agent["cacheWriteOneHour"]
    assert lifetimes == agent["cacheWrite"], agent["name"]


@pytest.mark.parametrize(
    ("name", "dollars"),
    [
        ("258-1", 53.69),
        ("250-1", 29.09),
        ("250-2", 51.93),
        ("264-2", 63.02),
        ("rebuild treatment", 29.39),
        ("rebuild control", 5.83),
    ],
)
def test_a_saved_builds_total_is_known_to_the_cent(name, dollars):
    assert round(SAVED_REPORTS[name]["total"]["dollars"], 2) == dollars


def test_the_rebuilds_pass_dollars_and_verdict_follow_its_reports(script):
    compare = script("compare_passes")
    comparison = REBUILD["comparison"]
    measures = comparison["measures"]
    judged = next(
        each
        for each in comparison["verdict"]["criteria"]
        if each["name"] == compare.DOLLARS_BELOW
    )
    criterion = next(
        each for each in compare.CRITERIA if each.name == compare.DOLLARS_BELOW
    )

    dollars = compare.pass_dollars(REBUILD["treatment"], REBUILD["control"])

    assert measures["passDollars"] == pytest.approx(dollars)
    assert measures[compare.DOLLARS_BELOW] == pytest.approx(dollars["below"])
    assert judged["value"] == pytest.approx(dollars["below"])
    assert judged["holds"] is criterion.holds(dollars["below"])
    assert comparison["verdict"]["holds"] is all(
        each["holds"] for each in comparison["verdict"]["criteria"]
    )


def models_of(saved, role):
    return sorted(
        {each["model"] for each in saved["agents"] if each["role"] == role}
    )


def test_the_rebuilds_dollar_goal_names_the_models_behind_each_figure():
    goal = REBUILD["goals"]["readingAndTestsDollarsPerThousandLines"]

    assert goal["asRun"]["models"] == {
        "baseline": {"reading": models_of(BUILDS["258-1"], "reading")},
        "rebuild": {
            "reading": models_of(REBUILD["treatment"], "reading"),
            "tests": models_of(REBUILD["treatment"], "tests"),
        },
    }


def rate_with_five_minute_writes(cost, saved, roles, model):
    dollars = sum(
        dollars_of_saved_tokens(
            cost,
            {
                **agent,
                "model": model,
                "cacheWriteFiveMinutes": agent["cacheWrite"],
                "cacheWriteOneHour": 0,
            },
        )
        for agent in saved["agents"]
        if agent["role"] in roles
    )
    return rate_of(
        {
            "dollars": dollars,
            "changedLines": saved["total"]["changedLines"],
        }
    )


def rates_at_one_models_prices(cost, model):
    return (
        rate_with_five_minute_writes(cost, BUILDS["258-1"], ["reading"], model),
        rate_with_five_minute_writes(
            cost, REBUILD["treatment"], ["reading", "tests"], model
        ),
    )


def test_the_rebuilds_dollar_goal_is_judged_at_its_reading_models_prices(cost):
    goal = REBUILD["goals"]["readingAndTestsDollarsPerThousandLines"]
    [comparison_model] = models_of(REBUILD["treatment"], "reading")
    baseline, rebuild = rates_at_one_models_prices(cost, comparison_model)

    assert goal["comparisonModel"] == comparison_model
    assert goal["cacheWrites"] == "five-minute"
    assert goal["baseline"] == round(baseline, 2)
    assert goal["rebuild"] == round(rebuild, 2)
    assert goal["target"] == round(baseline / 2, 2)
    assert goal["increase"] == round(rebuild / baseline - 1, 2)
    assert goal["met"] is (rebuild <= baseline / 2)


def test_the_rebuilds_cost_as_it_ran_stands_beside_the_judged_one():
    as_run = REBUILD["goals"]["readingAndTestsDollarsPerThousandLines"]["asRun"]
    baseline = BUILDS["258-1"]["roles"]["reading"]["dollarsPerThousandLines"]
    roles = REBUILD["treatment"]["roles"]
    rebuild = rate_of(
        {
            "dollars": roles["reading"]["dollars"] + roles["tests"]["dollars"],
            "changedLines": REBUILD["treatment"]["total"]["changedLines"],
        }
    )

    assert as_run["judged"] is False
    assert as_run["baseline"] == round(baseline, 2)
    assert as_run["rebuild"] == round(rebuild, 2)
    assert as_run["reduction"] == round(1 - rebuild / baseline, 2)


def test_the_rebuild_costs_more_at_the_first_builds_model_too(cost):
    goal = REBUILD["goals"]["readingAndTestsDollarsPerThousandLines"]
    [first_model] = models_of(BUILDS["258-1"], "reading")
    baseline, rebuild = rates_at_one_models_prices(cost, first_model)

    assert goal["atTheFirstBuildsModel"] == {
        "model": first_model,
        "baseline": round(baseline, 2),
        "rebuild": round(rebuild, 2),
        "increase": round(rebuild / baseline - 1, 2),
    }


def reading_dollars(saved, pass_id):
    return next(
        round(agent["dollars"], 2)
        for agent in saved["agents"]
        if agent["role"] == "reading" and agent["pass"] == pass_id
    )


@pytest.mark.parametrize("pass_id", ["a", "b", "c"])
def test_the_reading_passes_side_by_side_follow_the_reports(pass_id):
    side_by_side = next(
        each
        for each in REBUILD["readingPassesAgainstBaseline"]
        if each["pass"] == pass_id
    )

    assert side_by_side["dollars"] == [
        reading_dollars(BUILDS["258-1"], pass_id),
        reading_dollars(REBUILD["treatment"], pass_id),
    ]


def test_the_rebuilds_whole_cost_includes_the_control_and_its_refused_run(
    cost,
):
    treatment, control = (
        REBUILD[side]["total"]["dollars"] for side in ("treatment", "control")
    )
    refused = REBUILD["controlRefused"]
    whole = REBUILD["buildTotal"]

    assert refused["dollars"] == pytest.approx(
        dollars_of_saved_tokens(cost, refused)
    )
    assert whole["dollars"] == round(treatment, 2)
    assert whole["withControl"] == round(
        treatment + control + refused["dollars"], 2
    )


REPORTED_PASSES = {
    f"{prefix}{agent['role']}-{agent['pass']}": agent
    for prefix, side in (("", "treatment"), ("control-", "control"))
    for agent in REBUILD[side]["agents"]
    if agent["pass"]
}


@pytest.mark.parametrize("name", REPORTED_PASSES)
def test_a_rebuild_pass_costs_what_claude_code_reported(name):
    assert REPORTED_PASSES[name]["dollars"] == pytest.approx(
        REBUILD["cliReportedDollars"][name], abs=0.0001
    )
