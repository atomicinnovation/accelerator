from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
COORDINATOR = SKILL / "SKILL.md"
GLOSSARY = SKILL / "reference" / "glossary.md"
COORDINATOR_BYTE_BUDGET = 20_000


@pytest.fixture
def item_status(script):
    return script("item_status")


def glossary_defines_status(status):
    entry = f"- `{status}` — "
    return any(
        line.strip().startswith(entry)
        for line in GLOSSARY.read_text().splitlines()
    )


def test_the_glossary_defines_every_settled_status(item_status):
    undefined = [
        status
        for status in sorted(item_status.SETTLED)
        if not glossary_defines_status(status)
    ]

    assert undefined == []


def test_the_glossary_defines_the_deferred_status(item_status):
    assert glossary_defines_status(item_status.DEFERRED)


def test_the_coordinator_skill_stays_within_its_byte_budget():
    size = COORDINATOR.stat().st_size

    assert size < COORDINATOR_BYTE_BUDGET, (
        f"{COORDINATOR} is {size} bytes: move detail to reference/"
    )
