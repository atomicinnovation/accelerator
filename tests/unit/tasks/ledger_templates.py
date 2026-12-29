import re

from tasks.shared.sources import repo_root

LEDGER = repo_root() / "meta/measurements/PP-1014-experiment-ledger.md"

FIELD = re.compile(r"^- \*\*(?P<name>[^*]+)\*\*:", re.MULTILINE)
ITEM = re.compile(r"^  - (?P<item>.*)$", re.MULTILINE)
_TEMPLATE_BLOCK = re.compile(
    r"^```markdown\n(?P<template>.*?)^```$", re.DOTALL | re.MULTILINE
)


def ledger_section(text: str, heading: str) -> str:
    start = text.index(f"\n## {heading}\n")
    end = text.find("\n## ", start + 1)
    return text[start : end if end != -1 else len(text)]


def field_body(text: str, field: str) -> str:
    start = text.index(f"- **{field}**:")
    end = text.find("\n- **", start + 1)
    return text[start : end if end != -1 else None]


def ledger_templates() -> dict[str, str]:
    templates_section = ledger_section(LEDGER.read_text(), "Templates")
    kinds = re.split(r"^### (.+)$", templates_section, flags=re.MULTILINE)
    return {
        kind: _TEMPLATE_BLOCK.search(body)["template"]
        for kind, body in zip(kinds[1::2], kinds[2::2], strict=True)
    }


def _template_fields(kind: str) -> dict[str, str]:
    template = ledger_templates()[kind]
    starts = [match.start() for match in FIELD.finditer(template)]
    bodies = [
        template[start:end]
        for start, end in zip(starts, [*starts[1:], len(template)], strict=True)
    ]
    return {FIELD.match(body)["name"]: body for body in bodies}


def template_examples(kind: str) -> dict[str, list[str]]:
    return {
        field: ITEM.findall(body)
        for field, body in _template_fields(kind).items()
    }


def gate_change_fields() -> dict[str, str]:
    return _template_fields("Gate change")


def gate_change_examples() -> dict[str, list[str]]:
    return template_examples("Gate change")


def _filled_in(field: str, body: str) -> str:
    examples = ITEM.findall(body)
    if not examples:
        return body
    return "".join([f"- **{field}**:\n", *(f"  - {e}\n" for e in examples)])


def _example_entry(kind: str) -> str:
    template = ledger_templates()[kind]
    heading = template[: FIELD.search(template).start()]
    return heading + "".join(
        _filled_in(field, body)
        for field, body in _template_fields(kind).items()
    )


def gate_change_example_entry() -> str:
    return _example_entry("Gate change")


def ordinary_change_example_entry(commit: str) -> str:
    entry = _example_entry("Ordinary removal or rename")
    heading, _, fields = entry.partition("\n")
    _, _, subject = heading.partition(": ")
    filled = re.sub(
        r"^- \*\*Commit\*\*:.*$",
        f"- **Commit**: {commit}",
        fields,
        flags=re.MULTILINE,
    )
    return f"#### {commit[:12]}: {subject}\n{filled}"
