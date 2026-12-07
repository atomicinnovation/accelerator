from pathlib import Path

import pytest

FETCH_DOI = Path(__file__).resolve().parent / "fixtures/families/fetch_doi.rs"
GREETINGS = [
    "#[test]",
    "fn greets_ada() {",
    '    assert!(greet("Ada").starts_with("Hello"));',
    "}",
    "",
    "#[test]",
    "fn greets_bob() {",
    '    assert!(greet("Bob").starts_with("Hello"));',
    "}",
]
STORES = [
    "#[test]",
    "fn stores_a_record() {",
    "    let store = Store::open(PATH);",
    "    store.put(record(7));",
    "    assert_eq!(store.count(), 1);",
    "}",
    "",
    "#[test]",
    "fn stores_a_record_twice() {",
    "    let store = Store::open(PATH);",
    "    store.put(record(7));",
    "    store.put(record(7));",
    "    assert_eq!(store.count(), 1);",
    "}",
]


@pytest.fixture
def families(script):
    return script("test_families")


@pytest.fixture
def symbols(script):
    return script("symbols")


def added(lines):
    return {
        "status": "added",
        "hunks": [{"o": 0, "n": 1, "l": ["+" + line for line in lines]}],
    }


def passage_over(lines, path="tests/greet.rs", **fields):
    return {
        "id": "t-p1",
        "file": path,
        "side": "new",
        "start": 1,
        "end": len(lines),
        "part": "tests",
        **fields,
    }


def family(families, symbols, lines, path="tests/greet.rs", **fields):
    index = symbols.index({path: added(lines)})
    return families.family_of(passage_over(lines, path, **fields), lines, index)


def unverified(families, symbols, lines, path="tests/greet.rs", **fields):
    index = symbols.index({path: added(lines)})
    return families.unverified_family(
        passage_over(lines, path, **fields), lines, index
    )


def test_the_cases_are_the_tests_declared_in_the_span_in_order(
    families, symbols
):
    lines = [
        *GREETINGS,
        "",
        "#[test]",
        "fn greets_cy() {",
        '    assert!(greet("Cy").starts_with("Hello"));',
        "}",
    ]
    index = symbols.index({"tests/greet.rs": added(lines)})

    cases = families.cases_in(passage_over(lines, end=9), lines, index)

    assert [(case.name, case.line, case.end) for case in cases] == [
        ("greets_ada", 2, 4),
        ("greets_bob", 7, 9),
    ]


def test_tests_differing_in_one_literal_are_a_family_of_one_column(
    families, symbols
):
    found = family(families, symbols, GREETINGS)

    assert found.kind == "detected"
    assert found.table["rows"] == [
        {"name": "greets_ada", "values": ['"Ada"']},
        {"name": "greets_bob", "values": ['"Bob"']},
    ]


def test_a_column_is_headed_by_the_first_cases_line_with_holes_elided(
    families, symbols
):
    found = family(families, symbols, GREETINGS)

    assert found.table["columns"] == ['assert!(greet(…).starts_with("Hello"));']


def test_a_cases_differences_are_the_head_line_spans_of_its_tokens(
    families, symbols
):
    found = family(families, symbols, GREETINGS)

    first, second = found.cases
    assert (
        first["name"],
        first["line"],
        first["end"],
        first["likeness"],
        first["differs"],
    ) == ("greets_ada", 2, 4, 1.0, [])
    assert (second["name"], second["line"], second["end"]) == (
        "greets_bob",
        7,
        9,
    )
    assert second["differs"] == [[8, 18, 23]]
    assert 0.7 <= second["likeness"] < 1


def test_a_line_added_to_a_case_is_a_column_the_others_lack(families, symbols):
    found = family(families, symbols, STORES, path="tests/store.rs")

    assert found.kind == "detected"
    assert found.table == {
        "columns": ["+ let store = Store::open(PATH);"],
        "rows": [
            {"name": "stores_a_record", "values": ["—"]},
            {
                "name": "stores_a_record_twice",
                "values": ["store.put(record(7));"],
            },
        ],
    }
    assert found.cases[1]["differs"] == [[11, 4, 25]]


def test_tokens_dropped_from_a_case_are_a_column_it_lacks(families, symbols):
    dropped = [
        *STORES[:7],
        "#[test]",
        "fn stores_nothing() {",
        "    let store = Store::open(PATH);",
        "    assert_eq!(store.count(), 0);",
        "}",
    ]
    found = family(families, symbols, dropped, path="tests/store.rs")

    assert found.table["columns"] == [
        "store.put(record(7));",
        "assert_eq!(store.count(), …);",
    ]
    assert [row["values"] for row in found.table["rows"]] == [
        ["store.put(record(7));", "1"],
        ["—", "0"],
    ]


def test_a_family_of_more_than_six_columns_has_no_table_but_differs(
    families, symbols
):
    def case(name, values):
        body = [
            f"    assert_eq!(parse({value!r}.replace('a', \"\")), {n});"
            for n, value in enumerate(values)
        ]
        return [
            "#[test]",
            f"fn {name}() {{",
            "    let mut seen = Vec::new();",
            *body,
            "    seen.push(1);",
            "    assert!(seen.len() > 0);",
            "}",
        ]

    lines = [
        *case("parses_first", "abcdefghijklmn"),
        "",
        *case("parses_second", "ABCDEFGhijklmn"),
    ]

    found = family(families, symbols, lines)

    assert found.kind == "detected"
    assert found.table is None
    assert len(found.cases[1]["differs"]) == 7


def test_tests_less_than_0_7_alike_are_not_a_detected_family(families, symbols):
    lines = [
        *GREETINGS[:5],
        "#[test]",
        "fn counts() {",
        "    let store = Store::open(PATH);",
        "    assert_eq!(store.count(), 0);",
        "}",
    ]

    assert family(families, symbols, lines) is None


MIXED = [
    "#[test]",
    "fn an_absent_ticket_is_refused() {",
    "    let project = Project::new();",
    '    project.seed_ticket("1-a", absent());',
    "    let run = fetch(&project);",
    '    assert_eq!(run.code, Some(2), "{}", run.stderr);',
    "}",
    "",
    "#[test]",
    "fn a_live_ticket_is_refused() {",
    "    let shared = Project::new();",
    "    let held = shared.hold_ticket(PUBLIC);",
    '    shared.seed_ticket("4-d", live(&held, 20, Duration::from_secs(3)));',
    "    let run = fetch(&shared);",
    "    drop(held);",
    "    assert_eq!(run.code, Some(2));",
    "}",
]
ODD = [
    "",
    "#[test]",
    "fn the_clock_starts_at_zero() {",
    "    let clock = Clock::default();",
    "    assert_eq!(clock.now(), Duration::ZERO);",
    "}",
]


def test_a_declared_family_sharing_0_6_of_its_calls_is_verified(
    families, symbols
):
    assert family(families, symbols, MIXED) is None

    found = family(families, symbols, MIXED, family=True)

    assert found.kind == "declared"
    assert [case["name"] for case in found.cases] == [
        "an_absent_ticket_is_refused",
        "a_live_ticket_is_refused",
    ]
    assert unverified(families, symbols, MIXED, family=True) == []


def test_a_declared_case_sharing_less_than_0_6_is_named_with_its_share(
    families, symbols
):
    lines = [*MIXED, *ODD]

    assert family(families, symbols, lines, family=True) is None
    assert unverified(families, symbols, lines, family=True) == [
        "passage t-p1: declared family: case the_clock_starts_at_zero shares "
        "22% of the first case's calls; split it out or drop family"
    ]


def test_a_declared_family_with_fewer_than_two_tests_is_unverified(
    families, symbols
):
    assert family(families, symbols, GREETINGS[:4], family=True) is None
    assert unverified(families, symbols, GREETINGS[:4], family=True) == [
        "passage t-p1: declared family holds 1 test; drop family"
    ]


def test_family_set_on_a_passage_that_is_not_a_test_passage_is_a_problem(
    families,
):
    passage = passage_over(GREETINGS, family=True, part="production")

    assert families.family_problems(passage) == [
        "passage t-p1: family is only for test passages"
    ]


def test_a_family_on_a_passage_that_is_not_a_test_passage_is_not_unverified(
    families, symbols
):
    assert (
        unverified(families, symbols, GREETINGS, family=True, part="production")
        == []
    )


def test_the_fetch_doi_mismatch_family_has_four_cases_and_a_table(
    families, symbols
):
    lines = FETCH_DOI.read_text().splitlines()

    found = family(
        families, symbols, lines, path="cli/research-cli/tests/fetch_doi.rs"
    )

    assert found.kind == "detected"
    assert len(found.cases) == 4
    assert found.table["columns"] == [
        "project.seed_ticket( …",
        "+ );",
        "fetch(&project, &server, &presenting(PROCEEDINGS, …), &[]);",
        "run.stderr, …",
    ]
    assert [row["name"] for row in found.table["rows"]] == [
        case["name"] for case in found.cases
    ]
    assert all(
        len(row["values"]) == len(found.table["columns"])
        for row in found.table["rows"]
    )


def test_a_keyword_before_a_parenthesis_is_not_a_call(families, symbols):
    lines = [
        "def test_first():",
        "    assert (first(1) in (1, 2))",
        "def test_second():",
        "    assert (second(2) in (1, 2))",
    ]
    index = symbols.index({"tests/test_calls.py": added(lines)})
    passage = passage_over(lines, "tests/test_calls.py")

    first, second = families.cases_in(passage, lines, index)

    assert families.call_likeness(first, second) == 0


SPACED = [
    "#[test]",
    "fn a_first_request_waits_for_nothing() {",
    "    let gate = Gate::default();",
    "    assert_eq!(gate.wait(epoch()), Duration::ZERO);",
    "}",
    "#[test]",
    "fn a_request_is_spaced_after_the_last_finish() {",
    "    let gate = Gate::finished_at(later());",
    "    assert_eq!(gate.wait(now()), Duration::from_secs(3));",
    "}",
]


def test_a_declared_family_alike_enough_to_be_detected_is_verified(
    families, symbols
):
    assert (
        families.call_likeness(
            *families.cases_in(
                passage_over(SPACED),
                SPACED,
                symbols.index({"tests/greet.rs": added(SPACED)}),
            )
        )
        < 0.6
    )

    found = family(families, symbols, SPACED, family=True)

    assert found.kind == "declared"
    assert unverified(families, symbols, SPACED, family=True) == []
