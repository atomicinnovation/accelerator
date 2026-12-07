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


FETCH_DOI_PATH = "cli/research-cli/tests/fetch_doi.rs"


def fetch_doi_family(families, symbols, **fields):
    lines = FETCH_DOI.read_text().splitlines()
    return family(families, symbols, lines, path=FETCH_DOI_PATH, **fields)


def fetch_doi_cases(families, symbols):
    lines = FETCH_DOI.read_text().splitlines()
    index = symbols.index({FETCH_DOI_PATH: added(lines)})
    return families.cases_in(passage_over(lines, FETCH_DOI_PATH), lines, index)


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


def test_tests_differing_in_one_literal_are_a_detected_family(
    families, symbols
):
    found = family(families, symbols, GREETINGS)

    assert found.kind == "detected"
    assert [case["name"] for case in found.cases] == [
        "greets_ada",
        "greets_bob",
    ]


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


def test_the_fetch_doi_mismatch_family_has_four_cases(families, symbols):
    found = fetch_doi_family(families, symbols)

    assert found.kind == "detected"
    assert [case["line"] for case in found.cases] == [2, 23, 46, 62]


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


ARXIV, ANOTHER_DOI, MALFORMED, LIVE = range(4)
DOI = "10.1145/3448016.3457556"


def quoted_where(families, case, value):
    return [
        case.source[line - 1][start:end]
        for line, start, end in families.found_at(case, value)
    ]


@pytest.mark.parametrize(
    ("case", "value", "seen"),
    [
        (LIVE, "hold_service_ticket", ["hold_service_ticket"]),
        (LIVE, "live", ["live"]),
        (LIVE, "PUBLIC", ["PUBLIC", "PUBLIC"]),
        (LIVE, "4-dddddd", ["4-dddddd"] * 4),
        (LIVE, "E_DOI_TICKET_LIVE", ["E_DOI_TICKET_LIVE"]),
        (ARXIV, "graphs", ["graphs"]),
        (ARXIV, "fetch arxiv", ["fetch arxiv"]),
        (
            ANOTHER_DOI,
            "10.1145/3448016.3457556",
            ["10.1145/3448016.3457556"] * 2,
        ),
        (ANOTHER_DOI, "differing: doi", ["differing: doi"]),
        (MALFORMED, "42", ["42", "42", "42"]),
        (MALFORMED, '"42"', ['"42"']),
        (MALFORMED, "42-9f1c2a", ["42-9f1c2a"]),
    ],
)
def test_a_quoted_value_is_found_by_its_tokens_whatever_punctuation_meets_it(
    families, symbols, case, value, seen
):
    cases = fetch_doi_cases(families, symbols)

    assert quoted_where(families, cases[case], value) == seen


@pytest.mark.parametrize(
    ("case", "value"),
    [
        (MALFORMED, "42-9f1c2b"),
        (LIVE, "hold"),
        (LIVE, "ticket 4-ddd"),
        (ANOTHER_DOI, "hold_service_ticket"),
        (ARXIV, "fetch_arxiv"),
    ],
)
def test_a_value_its_case_does_not_hold_is_found_nowhere(
    families, symbols, case, value
):
    cases = fetch_doi_cases(families, symbols)

    assert families.found_at(cases[case], value) == []


def test_a_value_is_found_in_its_case_alone(families, symbols):
    arxiv, another_doi, *_ = fetch_doi_cases(families, symbols)

    assert [line for line, _, _ in families.found_at(arxiv, "1-aaaaaa")] == [
        6,
        11,
        16,
    ]
    assert families.found_at(arxiv, "PUBLIC") == []
    assert families.found_at(another_doi, "PUBLIC") == [[27, 8, 14]]


def test_a_line_that_differs_is_paired_with_the_first_cases_line(
    families, symbols
):
    found = family(families, symbols, GREETINGS)

    _, second = found.cases
    assert second["head"] == [5, 7]
    assert second["runs"] == [
        {"kind": "differs", "lines": [8, 8], "first": [3, 3]},
        {"kind": "same", "lines": [9, 9], "first": [4, 4]},
    ]
    assert second["firstDiffers"] == [[3, 18, 23]]


def test_a_line_added_to_a_case_differs_with_no_line_of_the_first(
    families, symbols
):
    found = family(families, symbols, STORES, path="tests/store.rs")

    first, second = found.cases
    assert "runs" not in first
    assert second["head"] == [7, 9]
    assert second["runs"] == [
        {"kind": "same", "lines": [10, 10], "first": [3, 3]},
        {"kind": "differs", "lines": [11, 11], "first": []},
        {"kind": "same", "lines": [12, 14], "first": [4, 6]},
    ]
    assert second["firstDiffers"] == []


def test_lines_differing_only_in_indentation_are_the_same(families, symbols):
    lines = [*GREETINGS[:7], "  " + GREETINGS[7].strip(), GREETINGS[8]]

    found = family(families, symbols, lines)

    assert found.cases[1]["runs"][1] == {
        "kind": "same",
        "lines": [9, 9],
        "first": [4, 4],
    }


def test_the_statements_every_case_shares_are_its_whole_lines_held_by_all(
    families, symbols
):
    found = fetch_doi_family(families, symbols)

    assert found.every_case == [
        "let project = Project::new();",
        "let server = proceedings_server();",
        'assert_eq!(run.code, Some(2), "{}", run.stderr);',
        "assert_eq!(server.hits(&works(PROCEEDINGS)), 0);",
    ]


def test_a_line_left_open_or_only_closing_is_no_statement(families, symbols):
    lines = [
        "def test_ada():",
        "    store = Store()",
        "    with store.open(",
        '        "ada"',
        "    ) as record:",
        "        assert record.name",
        "def test_bob():",
        "    store = Store()",
        "    with store.open(",
        '        "bob"',
        "    ) as record:",
        "        assert record.name",
    ]

    found = family(families, symbols, lines, path="tests/test_store.py")

    assert found.every_case == ["store = Store()", "assert record.name"]


def test_a_later_cases_echoes_are_its_head_and_the_lines_as_in_the_first(
    families,
    symbols,
):
    found = family(families, symbols, STORES, path="tests/store.rs")

    assert families.echoed_lines(found.cases) == {7, 8, 9, 10, 12, 13, 14}


FETCH_DOI_SUMMARY = {
    "outcomes": {
        "E_DOI_TICKET_MISMATCH": "the ticket was issued for another call",
        "E_DOI_TICKET_MALFORMED": "what was presented is not a ticket",
        "E_DOI_TICKET_LIVE": "the ticket is being presented right now",
    },
    "byTest": {
        "an_arxiv_ticket_presented_to_doi_is_a_mismatch": {
            "outcome": "E_DOI_TICKET_MISMATCH",
            "summary": "`1-aaaaaa` from a search for `graphs`, naming "
            "`fetch arxiv`",
        },
        "a_doi_ticket_presented_with_another_doi_is_a_mismatch": {
            "outcome": "E_DOI_TICKET_MISMATCH",
            "summary": "`1-aaaaaa` for another DOI, naming `differing: doi`",
        },
        "a_malformed_ticket_is_a_usage_error_before_any_request": {
            "outcome": "E_DOI_TICKET_MALFORMED",
            "summary": "`42` presented, showing the shape `42-9f1c2b`",
        },
        "a_ticket_another_call_is_presenting_is_a_usage_error": {
            "outcome": "E_DOI_TICKET_LIVE",
            "summary": "`4-dddddd` held by `hold_service_ticket`",
        },
    },
}
GREETINGS_SUMMARY = {
    "columns": ["Greeted"],
    "byTest": {
        "greets_ada": {"outcome": '"Hello"', "cells": ["`Ada`"]},
        "greets_bob": {"outcome": '"Hello"', "cells": ["`Bob`"]},
    },
}


def summary_notes(families, symbols, lines, path="tests/greet.rs", **fields):
    index = symbols.index({path: added(lines)})
    return families.summary_notes(
        passage_over(lines, path, **fields), lines, index
    )


def test_cases_expecting_different_outcomes_are_read_by_outcome(
    families, symbols
):
    found = fetch_doi_family(families, symbols, familySummary=FETCH_DOI_SUMMARY)

    assert found.view == "outcomes"


def test_cases_expecting_one_outcome_are_read_as_scenarios(families, symbols):
    found = family(
        families, symbols, GREETINGS, familySummary=GREETINGS_SUMMARY
    )

    assert found.view == "scenarios"


def test_a_family_without_a_summary_has_no_view_and_no_values(
    families, symbols
):
    found = family(families, symbols, GREETINGS)

    assert found.view is None
    assert all("values" not in case for case in found.cases)


def test_a_cases_values_are_its_outcome_then_each_value_it_quotes(
    families, symbols
):
    found = fetch_doi_family(families, symbols, familySummary=FETCH_DOI_SUMMARY)

    arxiv = found.cases[ARXIV]
    assert [value["text"] for value in arxiv["values"]] == [
        "E_DOI_TICKET_MISMATCH",
        "1-aaaaaa",
        "graphs",
        "fetch arxiv",
    ]
    assert arxiv["values"][2]["at"] == [[7, 47, 53]]


def test_a_value_quoted_in_a_cell_is_checked_like_one_in_a_summary(
    families, symbols
):
    found = family(
        families, symbols, GREETINGS, familySummary=GREETINGS_SUMMARY
    )

    assert found.cases[1]["values"] == [
        {"text": '"Hello"', "at": [[8, 37, 44]]},
        {"text": "Bob", "at": [[8, 19, 22]]},
    ]


def test_a_value_its_case_does_not_hold_is_a_note_and_left_unfound(
    families, symbols
):
    lines = FETCH_DOI.read_text().splitlines()

    notes = summary_notes(
        families,
        symbols,
        lines,
        path=FETCH_DOI_PATH,
        familySummary=FETCH_DOI_SUMMARY,
    )

    assert notes == [
        "passage t-p1: familySummary: case "
        "a_malformed_ticket_is_a_usage_error_before_any_request quotes "
        "`42-9f1c2b`, which its code does not hold"
    ]
    found = fetch_doi_family(families, symbols, familySummary=FETCH_DOI_SUMMARY)
    assert found.cases[MALFORMED]["values"][-1] == {
        "text": "42-9f1c2b",
        "at": [],
    }


def test_a_summary_of_a_case_the_family_lacks_is_a_note(families, symbols):
    summary = {
        **GREETINGS_SUMMARY,
        "byTest": {
            **GREETINGS_SUMMARY["byTest"],
            "greets_cy": {"outcome": "x"},
        },
    }

    notes = summary_notes(families, symbols, GREETINGS, familySummary=summary)

    assert notes == [
        "passage t-p1: familySummary names greets_cy, which is not a case of "
        "its family"
    ]


def test_cells_that_do_not_match_the_columns_are_a_note(families, symbols):
    summary = {
        **GREETINGS_SUMMARY,
        "byTest": {
            **GREETINGS_SUMMARY["byTest"],
            "greets_bob": {"outcome": '"Hello"', "cells": ["`Bob`", "no"]},
        },
    }

    notes = summary_notes(families, symbols, GREETINGS, familySummary=summary)

    assert notes == [
        "passage t-p1: familySummary: case greets_bob gives 2 cells for 1 "
        "column"
    ]


def test_a_summary_on_tests_that_form_no_family_is_a_note(families, symbols):
    notes = summary_notes(
        families, symbols, GREETINGS[:4], familySummary=GREETINGS_SUMMARY
    )

    assert notes == [
        "passage t-p1: familySummary is only for a family of tests; it is "
        "not shown"
    ]
