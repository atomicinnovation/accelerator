"""What a build of a deck cost, per pass, from its session's transcripts.

Usage: build_cost.py SESSION_JSONL [--workspace DIR] [--since ISO]
       [--until ISO] [--json]

The main session is one row, and every subagent spawned inside the window
is another, beside the session in `<session>/subagents/`. A subagent's
turns all count, however long it ran past the window. A line of the
transcript repeats its API message's usage for every block it carries, so
usage is counted once per message. Prices are list prices, in dollars per
million tokens, with every cache write at the five-minute rate.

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


@dataclass(frozen=True)
class Price:
    input: float
    cache_write: float
    cache_read: float
    output: float


PRICES = {
    "opus": Price(input=15, cache_write=18.75, cache_read=1.50, output=75),
    "sonnet": Price(input=3, cache_write=3.75, cache_read=0.30, output=15),
    "haiku": Price(input=1, cache_write=1.25, cache_read=0.10, output=5),
}
PRICE_CLASS_OF = (
    ("opus", "opus"),
    ("fable", "opus"),
    ("sonnet", "sonnet"),
    ("haiku", "haiku"),
)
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
        super().__init__(f"no price class for model {model}")


def price_of(model: str) -> Price:
    for fragment, price_class in PRICE_CLASS_OF:
        if fragment in model.lower():
            return PRICES[price_class]
    raise UnpricedModelError(model)


@dataclass(frozen=True)
class Turn:
    model: str
    input: int
    cache_write: int
    cache_read: int
    output: int

    @property
    def context(self) -> int:
        return self.input + self.cache_write + self.cache_read

    def dollars(self) -> float:
        price = price_of(self.model)
        return (
            self.input * price.input
            + self.cache_write * price.cache_write
            + self.cache_read * price.cache_read
            + self.output * price.output
        ) / TOKENS_PER_PRICE

    def merged(self, repeat: Turn) -> Turn:
        return Turn(
            self.model,
            max(self.input, repeat.input),
            max(self.cache_write, repeat.cache_write),
            max(self.cache_read, repeat.cache_read),
            max(self.output, repeat.output),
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
    return Turn(
        message.get("model", ""),
        usage.get("input_tokens") or 0,
        usage.get("cache_creation_input_tokens") or 0,
        usage.get("cache_read_input_tokens") or 0,
        usage.get("output_tokens") or 0,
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
    return {"agents": rows, "roles": roles, "total": total}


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
CAPTION = (
    "Dollars are at list prices. Context is a turn's input, cache writes "
    "and cache reads. A role's changed lines, and its cost per 1,000 of "
    "them, count only the passes whose lines are known; the total's are "
    "the whole pull request's."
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
    except (UnreadableTranscriptError, UnpricedModelError) as error:
        print(f"build_cost.py: {error}", file=sys.stderr)
        return 2
    if arguments.json:
        print(json.dumps(figures, indent=1))
    else:
        print(as_markdown(figures), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
