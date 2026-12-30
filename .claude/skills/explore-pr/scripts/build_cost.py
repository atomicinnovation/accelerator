"""What a build of a deck cost, per pass, from its session's transcripts.

Usage: build_cost.py SESSION_JSONL [--workspace DIR] [--since ISO]
       [--until ISO] [--json]

The main session is one row, and every subagent spawned inside the window
is another, beside the session in `<session>/subagents/`. A subagent's
turns all count, however long it ran past the window. A line of the
transcript repeats its API message's usage for every block it carries, so
usage is counted once per message. Prices are list prices, in dollars per
million tokens, with each cache write at the rate of its recorded lifetime.
Fast mode, US-only inference and web searches are not counted.

Given the build's WORKSPACE, a pass's changed lines come from its bundle
manifest, `briefs/bundle-<pass>.json`, or else from the paths its files
summary, `content/files-<pass>.json`, lists in `data/diff.json`.
"""

import argparse
import json
import re
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

PRICES_READ_ON = "2026-12-30"
PRICES_SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing"
LONG_PROMPT_TOKENS = 100_000


@dataclass(frozen=True, kw_only=True)
class Price:
    input: float
    cache_write_five_minutes: float
    cache_write_one_hour: float
    cache_read: float
    output: float


FABLE_5_2 = Price(
    input=8,
    cache_write_five_minutes=10,
    cache_write_one_hour=16,
    cache_read=0.20,
    output=40,
)
FABLE_5_1 = Price(
    input=10,
    cache_write_five_minutes=12.50,
    cache_write_one_hour=20,
    cache_read=0.25,
    output=50,
)
FABLE_5 = Price(
    input=10,
    cache_write_five_minutes=12.50,
    cache_write_one_hour=20,
    cache_read=1,
    output=50,
)
OPUS_5_5 = Price(
    input=4,
    cache_write_five_minutes=5,
    cache_write_one_hour=8,
    cache_read=0.20,
    output=20,
)
OPUS_5 = Price(
    input=5,
    cache_write_five_minutes=6.25,
    cache_write_one_hour=10,
    cache_read=0.50,
    output=25,
)
SONNET_5_5 = Price(
    input=2,
    cache_write_five_minutes=2.50,
    cache_write_one_hour=4,
    cache_read=0.10,
    output=10,
)
SONNET_5 = Price(
    input=2,
    cache_write_five_minutes=2.50,
    cache_write_one_hour=4,
    cache_read=0.20,
    output=10,
)
SONNET_4_6 = Price(
    input=3,
    cache_write_five_minutes=3.75,
    cache_write_one_hour=6,
    cache_read=0.30,
    output=15,
)
HAIKU_5_5 = Price(
    input=0.10,
    cache_write_five_minutes=0.125,
    cache_write_one_hour=0.20,
    cache_read=0.01,
    output=0.50,
)
HAIKU_5_5_LONG_PROMPT = Price(
    input=0.50,
    cache_write_five_minutes=0.625,
    cache_write_one_hour=1,
    cache_read=0.05,
    output=2.50,
)
HAIKU_4_5 = Price(
    input=1,
    cache_write_five_minutes=1.25,
    cache_write_one_hour=2,
    cache_read=0.10,
    output=5,
)

PRICES = {
    "claude-fable-5-2": FABLE_5_2,
    "claude-mythos-5-2": FABLE_5_2,
    "claude-fable-5-1": FABLE_5_1,
    "claude-mythos-5-1": FABLE_5_1,
    "claude-fable-5": FABLE_5,
    "claude-mythos-5": FABLE_5,
    "claude-opus-5-6": OPUS_5_5,
    "claude-opus-5-5": OPUS_5_5,
    "claude-opus-5": OPUS_5,
    "claude-opus-4-8": OPUS_5,
    "claude-opus-4-7": OPUS_5,
    "claude-opus-4-6": OPUS_5,
    "claude-opus-4-5": OPUS_5,
    "claude-opus-4-5-20251101": OPUS_5,
    "claude-sonnet-5-6": SONNET_5_5,
    "claude-sonnet-5-5": SONNET_5_5,
    "claude-sonnet-5": SONNET_5,
    "claude-sonnet-4-6": SONNET_4_6,
    "claude-haiku-5-5": HAIKU_5_5,
    "claude-haiku-4-5": HAIKU_4_5,
    "claude-haiku-4-5-20251001": HAIKU_4_5,
}
LONG_PROMPT_PRICES = {"claude-haiku-5-5": HAIKU_5_5_LONG_PROMPT}
ROLE_OF = (("design", "design"), ("tests", "tests"), ("", "reading"))
PASS_ID = re.compile(r"\bpass\s+([A-Za-z]|[A-Za-z]?\d+)\b", re.IGNORECASE)
MAIN_SESSION = "main session"
ORCHESTRATION = "orchestration"
SPAWNING_TOOLS = ("Agent", "Task")
SYNTHETIC_MODEL = "<synthetic>"
TOKENS_PER_PRICE = 1_000_000
LINES_PER_RATE = 1_000


class UnreadableTranscriptError(Exception):
    def __init__(self, transcript: Path, reason: str) -> None:
        super().__init__(f"cannot read {transcript}: {reason}")


class UnpricedModelError(ValueError):
    def __init__(self, model: str) -> None:
        super().__init__(
            f"no list price for model {model}; add it to PRICES from "
            f"{PRICES_SOURCE}, and set PRICES_READ_ON to the day you read it"
        )


class UnknownCacheLifetimeError(ValueError):
    def __init__(
        self, transcript: Path, message_id: str, cache_writes: int, turn: Turn
    ) -> None:
        super().__init__(
            f"{transcript}: message {message_id} has {cache_writes} "
            f"cache-write tokens, but records "
            f"{turn.cache_write_five_minutes} five-minute and "
            f"{turn.cache_write_one_hour} one-hour ones, so the cache "
            f"lifetime of its writes is not known"
        )


def price_of(model: str, context: int) -> Price:
    if model not in PRICES:
        raise UnpricedModelError(model)
    if context > LONG_PROMPT_TOKENS:
        return LONG_PROMPT_PRICES.get(model, PRICES[model])
    return PRICES[model]


@dataclass(frozen=True)
class Turn:
    model: str
    input: int
    cache_write_five_minutes: int
    cache_write_one_hour: int
    cache_read: int
    output: int

    @property
    def cache_write(self) -> int:
        return self.cache_write_five_minutes + self.cache_write_one_hour

    @property
    def context(self) -> int:
        return self.input + self.cache_write + self.cache_read

    def dollars(self) -> float:
        price = price_of(self.model, self.context)
        return (
            self.input * price.input
            + self.cache_write_five_minutes * price.cache_write_five_minutes
            + self.cache_write_one_hour * price.cache_write_one_hour
            + self.cache_read * price.cache_read
            + self.output * price.output
        ) / TOKENS_PER_PRICE

    def merged(self, repeat: Turn) -> Turn:
        return Turn(
            model=self.model,
            input=max(self.input, repeat.input),
            cache_write_five_minutes=max(
                self.cache_write_five_minutes, repeat.cache_write_five_minutes
            ),
            cache_write_one_hour=max(
                self.cache_write_one_hour, repeat.cache_write_one_hour
            ),
            cache_read=max(self.cache_read, repeat.cache_read),
            output=max(self.output, repeat.output),
        )


@dataclass(frozen=True)
class Window:
    since: datetime | None = None
    until: datetime | None = None

    def holds(self, moment: datetime | None) -> bool:
        if moment is None:
            return self.since is None and self.until is None
        return (self.since is None or moment >= self.since) and (
            self.until is None or moment < self.until
        )


def moment_of(text: str) -> datetime:
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def usage_totals(turns: Sequence[Turn]) -> dict:
    contexts = [turn.context for turn in turns]
    return {
        "turns": len(turns),
        "meanContext": round(sum(contexts) / len(contexts)) if turns else 0,
        "peakContext": max(contexts, default=0),
        "input": sum(turn.input for turn in turns),
        "cacheRead": sum(turn.cache_read for turn in turns),
        "cacheWrite": sum(turn.cache_write for turn in turns),
        "cacheWriteFiveMinutes": sum(
            turn.cache_write_five_minutes for turn in turns
        ),
        "cacheWriteOneHour": sum(turn.cache_write_one_hour for turn in turns),
        "output": sum(turn.output for turn in turns),
        "dollars": sum(turn.dollars() for turn in turns),
    }


def per_thousand_lines(
    dollars: float, changed_lines: int | None
) -> float | None:
    if not changed_lines:
        return None
    return dollars / (changed_lines / LINES_PER_RATE)


@dataclass(frozen=True)
class Agent:
    name: str
    role: str
    pass_id: str | None
    turns: tuple[Turn, ...]

    @property
    def models(self) -> str:
        return ", ".join(sorted({turn.model for turn in self.turns}))

    def summary(self, changed_lines: int | None) -> dict:
        usage = usage_totals(self.turns)
        return {
            "name": self.name,
            "role": self.role,
            "pass": self.pass_id,
            "model": self.models,
            **usage,
            "changedLines": changed_lines,
            "dollarsPerThousandLines": per_thousand_lines(
                usage["dollars"], changed_lines
            ),
        }


def entries_of(transcript: Path) -> Iterator[dict]:
    try:
        lines = transcript.read_text(encoding="utf-8").split("\n")
    except OSError as error:
        raise UnreadableTranscriptError(transcript, error.strerror) from error
    except UnicodeDecodeError as error:
        raise UnreadableTranscriptError(
            transcript, "it is not valid UTF-8"
        ) from error
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            yield json.loads(line)
        except json.JSONDecodeError as error:
            raise UnreadableTranscriptError(
                transcript, f"line {number} is not JSON"
            ) from error


def stamped_in(entry: dict, window: Window) -> bool:
    stamp = entry.get("timestamp")
    return stamp is not None and window.holds(moment_of(stamp))


def turn_of(message: dict) -> Turn:
    usage = message["usage"]
    lifetimes = usage.get("cache_creation") or {}
    return Turn(
        model=message.get("model", ""),
        input=usage.get("input_tokens") or 0,
        cache_write_five_minutes=lifetimes.get("ephemeral_5m_input_tokens")
        or 0,
        cache_write_one_hour=lifetimes.get("ephemeral_1h_input_tokens") or 0,
        cache_read=usage.get("cache_read_input_tokens") or 0,
        output=usage.get("output_tokens") or 0,
    )


def turns_in(transcript: Path, window: Window) -> tuple[Turn, ...]:
    by_message: dict[str, Turn] = {}
    for entry in entries_of(transcript):
        message = entry.get("message") or {}
        if (
            entry.get("type") != "assistant"
            or not message.get("usage")
            or message.get("model") == SYNTHETIC_MODEL
            or not stamped_in(entry, window)
        ):
            continue
        key = message.get("id") or entry.get("uuid")
        turn = turn_of(message)
        cache_writes = message["usage"].get("cache_creation_input_tokens") or 0
        if turn.cache_write != cache_writes:
            raise UnknownCacheLifetimeError(transcript, key, cache_writes, turn)
        held = by_message.get(key)
        by_message[key] = held.merged(turn) if held else turn
    return tuple(by_message.values())


def spawns_in(transcript: Path) -> dict[str, datetime]:
    spawns = {}
    for entry in entries_of(transcript):
        content = (entry.get("message") or {}).get("content")
        if entry.get("type") != "assistant" or not isinstance(content, list):
            continue
        for block in content:
            if (
                block.get("type") == "tool_use"
                and block.get("name") in SPAWNING_TOOLS
            ):
                spawns[block["id"]] = moment_of(entry["timestamp"])
    return spawns


def role_of(description: str) -> str:
    lowered = description.lower()
    return next(role for word, role in ROLE_OF if word in lowered)


def pass_id_of(description: str) -> str | None:
    found = PASS_ID.search(description)
    return found.group(1).lower() if found else None


def read_json(path: Path) -> object:
    return json.loads(path.read_text())


def agents_of(session: Path, window: Window) -> list[Agent]:
    main = Agent(MAIN_SESSION, ORCHESTRATION, None, turns_in(session, window))
    subagents_dir = session.with_suffix("") / "subagents"
    transcripts = sorted(subagents_dir.glob("agent-*.jsonl"))
    spawned_at = spawns_in(session)
    for transcript in transcripts:
        spawned_at |= spawns_in(transcript)
    subagents = []
    for transcript in transcripts:
        meta = read_json(transcript.with_suffix(".meta.json"))
        if not window.holds(spawned_at.get(meta.get("toolUseId"))):
            continue
        description = meta.get("description") or transcript.stem
        subagents.append(
            Agent(
                description,
                role_of(description),
                pass_id_of(description),
                turns_in(transcript, Window()),
            )
        )
    return [main, *sorted(subagents, key=lambda agent: agent.name)]


def diff_of(workspace: Path) -> dict | None:
    diff = workspace / "data" / "diff.json"
    return read_json(diff) if diff.exists() else None


def lines_changed(entry: dict | None) -> int:
    return (entry or {}).get("add", 0) + (entry or {}).get("del", 0)


def changed_lines_of(workspace: Path, pass_id: str) -> int | None:
    bundle = workspace / "briefs" / f"bundle-{pass_id}.json"
    if bundle.exists():
        return read_json(bundle)["changedLines"]
    files = workspace / "content" / f"files-{pass_id}.json"
    diff = diff_of(workspace)
    if not files.exists() or diff is None:
        return None
    return sum(
        lines_changed(diff.get(entry["path"])) for entry in read_json(files)
    )


def pull_request_changed_lines(workspace: Path) -> int | None:
    diff = diff_of(workspace)
    return None if diff is None else sum(map(lines_changed, diff.values()))


def tally(agents: Sequence[Agent]) -> dict:
    usage = usage_totals([turn for agent in agents for turn in agent.turns])
    return {
        "agents": len(agents),
        "meanTurns": usage["turns"] / len(agents),
        **usage,
    }


def role_tally(agents: Sequence[Agent], rows: Sequence[dict]) -> dict:
    measured = [row for row in rows if row["changedLines"] is not None]
    changed_lines = (
        sum(row["changedLines"] for row in measured) if measured else None
    )
    return {
        **tally(agents),
        "changedLines": changed_lines,
        "dollarsPerThousandLines": per_thousand_lines(
            sum(row["dollars"] for row in measured), changed_lines
        ),
    }


def report(agents: list[Agent], workspace: Path | None) -> dict:
    def changed_lines(agent: Agent) -> int | None:
        if workspace is None or agent.pass_id is None:
            return None
        return changed_lines_of(workspace, agent.pass_id)

    rows = [agent.summary(changed_lines(agent)) for agent in agents]
    by_role: dict[str, list[tuple[Agent, dict]]] = {}
    for agent, row in zip(agents, rows, strict=True):
        by_role.setdefault(agent.role, []).append((agent, row))
    roles = {
        role: role_tally(*zip(*members, strict=True))
        for role, members in by_role.items()
    }
    total = tally(agents)
    total_lines = (
        None if workspace is None else pull_request_changed_lines(workspace)
    )
    total["changedLines"] = total_lines
    total["dollarsPerThousandLines"] = per_thousand_lines(
        total["dollars"], total_lines
    )
    return {
        "prices": {"readOn": PRICES_READ_ON, "source": PRICES_SOURCE},
        "agents": rows,
        "roles": roles,
        "total": total,
    }


FIGURE_HEADINGS = (
    "Turns",
    "Mean context",
    "Peak context",
    "Cache read",
    "Cache write",
    "Output",
    "Dollars",
    "Changed lines",
    "$ per 1,000 lines",
)
UNKNOWN = "-"
CHARGES_LEFT_OUT = (
    "Fast mode, US-only inference and web searches are not counted."
)
CAPTION = (
    f"Dollars are at the list prices read on {PRICES_READ_ON} from "
    f"{PRICES_SOURCE}. {CHARGES_LEFT_OUT} Context is a turn's input, "
    "cache writes and cache reads. A role's changed lines, and its cost per "
    "1,000 of them, count only the passes whose lines are known; the total's "
    "are the whole pull request's."
)


def count_text(count: int | None) -> str:
    return UNKNOWN if count is None else f"{count:,}"


def dollars_text(amount: float | None) -> str:
    return UNKNOWN if amount is None else f"${amount:,.2f}"


def figure_cells(row: dict) -> list[str]:
    return [
        *map(
            count_text,
            (
                row["turns"],
                row["meanContext"],
                row["peakContext"],
                row["cacheRead"],
                row["cacheWrite"],
                row["output"],
            ),
        ),
        dollars_text(row["dollars"]),
        count_text(row["changedLines"]),
        dollars_text(row["dollarsPerThousandLines"]),
    ]


def table(headings: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    return "\n".join(
        "| " + " | ".join(cells) + " |"
        for cells in (headings, ["---"] * len(headings), *rows)
    )


def as_markdown(figures: dict) -> str:
    agents = table(
        ("Agent", "Role", "Model", *FIGURE_HEADINGS),
        [
            [row["name"], row["role"], row["model"], *figure_cells(row)]
            for row in figures["agents"]
        ],
    )
    roles = table(
        ("Role", "Agents", "Mean turns", *FIGURE_HEADINGS),
        [
            [
                name,
                str(row["agents"]),
                f"{row['meanTurns']:.1f}",
                *figure_cells(row),
            ]
            for name, row in [
                *figures["roles"].items(),
                ("**Total**", figures["total"]),
            ]
        ],
    )
    return (
        f"# Build cost\n\n{CAPTION}\n\n## Agents\n\n{agents}\n\n"
        f"## By role\n\n{roles}\n"
    )


def window_from(arguments: argparse.Namespace) -> Window:
    return Window(
        since=moment_of(arguments.since) if arguments.since else None,
        until=moment_of(arguments.until) if arguments.until else None,
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="build_cost.py",
        description="What a deck's build cost, per pass, from its session.",
        epilog=CHARGES_LEFT_OUT,
    )
    parser.add_argument("session", type=Path)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--since")
    parser.add_argument("--until")
    parser.add_argument("--json", action="store_true")
    arguments = parser.parse_args(argv)
    try:
        figures = report(
            agents_of(arguments.session, window_from(arguments)),
            arguments.workspace,
        )
    except (
        UnreadableTranscriptError,
        UnpricedModelError,
        UnknownCacheLifetimeError,
    ) as error:
        print(f"build_cost.py: {error}", file=sys.stderr)
        return 2
    if arguments.json:
        print(json.dumps(figures, indent=1))
    else:
        print(as_markdown(figures), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
