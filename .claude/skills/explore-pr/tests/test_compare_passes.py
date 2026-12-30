import json

import pytest

SOURCE = ["fn store() {", "    disk.write();", "}"]
TESTS = [f"fn case_{n}() {{ store(); }}" for n in range(1, 13)]
FIGURE = {
    "id": "f-engine",
    "kind": "svg",
    "title": "Shape",
    "svg": "<svg viewBox='0 0 1 1'/>",
}
INVARIANTS = [
    {"id": "i-written", "statement": "Every store is written."},
    {"id": "i-once", "statement": "A store is written once."},
]
FINDINGS = [
    {"id": "R1-01", "title": "One", "file": "src/a.rs", "start": 1},
    {"id": "R1-02", "title": "Two", "file": "src/a.rs", "start": 2},
]


def added(*lines):
    return {
        "status": "added",
        "add": len(lines),
        "del": 0,
        "hunks": [{"o": 0, "n": 1, "l": [f"+{line}" for line in lines]}],
    }


DIFF = {"src/a.rs": added(*SOURCE), "tests/a.rs": added(*TESTS)}


def pinning(passage_id, start, end, pins=("i-written",), **fields):
    return {
        "id": passage_id,
        "file": "tests/a.rs",
        "start": start,
        "end": end,
        "anchor": TESTS[start - 1],
        "weight": "supporting",
        "note": f"Case {start} stores once.",
        "pins": list(pins),
        **fields,
    }


def one_per_line(**fields):
    return [
        pinning(f"engine-t{n}", n, n, **fields)
        for n in range(1, len(TESTS) + 1)
    ]


def deck(root, tests, finding_checks=()):
    (root / "content").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "head/src").mkdir(parents=True)
    (root / "head/tests").mkdir()
    (root / "head/src/a.rs").write_text("\n".join(SOURCE) + "\n")
    (root / "head/tests/a.rs").write_text("\n".join(TESTS) + "\n")
    (root / "data/diff.json").write_text(json.dumps(DIFF))
    (root / "explore.json").write_text(
        json.dumps(
            {"pr": {"number": 1}, "depth": "standard", "chapters": ["engine"]}
        )
    )
    (root / "content/files.json").write_text(
        json.dumps(
            [
                {
                    "path": path,
                    "summary": "s",
                    "risk": "low",
                    "chapter": "engine",
                }
                for path in DIFF
            ]
        )
    )
    (root / "content/readiness.json").write_text(
        json.dumps({"recommendation": "comment", "summary": "s"})
    )
    (root / "content/findings.json").write_text(json.dumps(FINDINGS))
    chapter = {
        "id": "engine",
        "title": "Engine",
        "figures": [FIGURE],
        "abstractions": [{"id": "a-engine", "name": "Engine"}],
        "invariants": INVARIANTS,
        "passages": [
            {
                "id": "engine-p1",
                "file": "src/a.rs",
                "start": 1,
                "end": 3,
                "anchor": "fn store()",
                "weight": "supporting",
                "note": "Where every store reaches the disk.",
                "carries": ["a-engine", "i-written", "i-once"],
            }
        ],
        "findingChecks": list(finding_checks),
    }
    (root / "content/chapter-engine.json").write_text(json.dumps(chapter))
    (root / "content/tests-engine.json").write_text(
        json.dumps({"chapter": "engine", "passages": tests, "tests": []})
    )
    return root


@pytest.fixture
def compare(script):
    return script("compare_passes")


def model_of(compare, root):
    return compare.Deck.of(root)


def test_pins_agree_where_the_passages_owning_a_line_share_a_pin(
    tmp_path, compare
):
    control = deck(
        tmp_path / "control",
        [
            pinning("engine-t1", 1, 6, pins=["i-written"]),
            pinning("engine-t2", 7, 12, pins=["i-once"]),
        ],
    )
    treatment = deck(
        tmp_path / "treatment",
        [pinning("engine-t1", 1, 12, pins=["i-written"])],
    )

    agreement = compare.pin_agreement(
        model_of(compare, treatment), model_of(compare, control), ["engine"]
    )

    assert agreement == 0.5


def test_pins_agree_only_over_the_chapters_compared(tmp_path, compare):
    control = deck(tmp_path / "control", one_per_line())
    treatment = deck(tmp_path / "treatment", one_per_line(pins=["i-once"]))

    agreement = compare.pin_agreement(
        model_of(compare, treatment), model_of(compare, control), ["doi"]
    )

    assert agreement is None


def test_finding_check_verdicts_are_compared_by_id(tmp_path, compare):
    control = deck(
        tmp_path / "control",
        one_per_line(),
        [
            {"id": "R1-01", "verdict": "confirmed"},
            {"id": "R1-02", "verdict": "disputed"},
        ],
    )
    treatment = deck(
        tmp_path / "treatment",
        one_per_line(),
        [
            {"id": "R1-01", "verdict": "confirmed"},
            {"id": "R1-02", "verdict": "confirmed"},
        ],
    )

    verdicts = compare.finding_check_agreement(
        model_of(compare, treatment), model_of(compare, control), ["engine"]
    )

    assert verdicts == {"compared": 2, "agree": 1, "differ": ["R1-02"]}


def test_warnings_are_counted_for_the_chapters_compared(tmp_path, compare):
    clean = deck(tmp_path / "control", one_per_line())
    unpinned = deck(
        tmp_path / "treatment",
        [*one_per_line()[:-1], pinning("engine-t12", 12, 12, pins=())],
    )

    assert compare.warnings_for(clean, ["engine"]) == 0
    assert compare.warnings_for(unpinned, ["engine"]) == 1
    assert compare.warnings_for(unpinned, ["doi"]) == 0


def test_words_are_reported_by_weight_against_the_budgets(tmp_path, compare):
    wordy = " ".join(["word"] * 25)
    root = deck(
        tmp_path,
        [
            pinning("engine-t1", 1, 6, note="Six cases store once."),
            pinning("engine-t2", 7, 12, note=wordy),
        ],
    )

    words = compare.words_by_weight(model_of(compare, root), ["engine"])

    assert words == {
        "supporting": {
            "passages": 2,
            "words": 29,
            "average": 14.5,
            "budget": 20,
            "over": 1,
        }
    }


def sampled(tmp_path, compare, seed=7):
    treatment = deck(tmp_path / "treatment", one_per_line())
    control = deck(tmp_path / "control", one_per_line(pins=["i-once"]))
    return compare.blind_sample(
        model_of(compare, treatment),
        model_of(compare, control),
        ["engine"],
        seed,
    )


def test_a_blind_sample_takes_ten_passages_of_each_deck_under_labels(
    tmp_path, compare
):
    sample = sampled(tmp_path, compare)

    assert [item.label for item in sample.items] == [
        f"S{n}" for n in range(1, 21)
    ]
    decks = [sample.key[item.label]["deck"] for item in sample.items]
    assert decks.count("treatment") == decks.count("control") == 10


def test_a_fixed_seed_gives_a_fixed_sample(tmp_path, compare):
    first = sampled(tmp_path / "one", compare)
    again = sampled(tmp_path / "two", compare)
    other = sampled(tmp_path / "three", compare, seed=8)

    assert first.key == again.key
    assert first.key != other.key


def test_the_sample_shows_code_beside_each_note_and_hides_the_key(
    tmp_path, compare
):
    sample = sampled(tmp_path, compare)

    written = compare.sample_markdown(sample)

    for item in sample.items:
        assert f"## {item.label}" in written
    assert "Case 3 stores once." in written
    assert "fn case_3() { store(); }" in written
    assert "Every store is written." in written
    assert "treatment" not in written
    assert "control" not in written
    assert "engine-t" not in written


def test_scores_are_joined_to_the_key_to_count_inaccurate_notes(
    tmp_path, compare
):
    sample = sampled(tmp_path, compare)
    scores = {
        item.label: {
            "accurate": "no"
            if sample.key[item.label]["deck"] == "treatment"
            and item.label in ("S1", "S2", "S3", "S4", "S5", "S6", "S7")
            else "yes",
            "beyondTheCode": True,
        }
        for item in sample.items
    }
    treatment_wrong = sum(
        1
        for label in ("S1", "S2", "S3", "S4", "S5", "S6", "S7")
        if sample.key[label]["deck"] == "treatment"
    )

    counted = compare.inaccurate_notes(sample.key, scores)

    assert counted["treatment"]["inaccurate"] == treatment_wrong
    assert counted["control"]["inaccurate"] == 0
    assert counted["treatment"]["scored"] == counted["control"]["scored"] == 10
    assert counted["treatment"]["beyondTheCode"] == 10


PRICES_READ_ON = "2026-12-30"


def cost_report(*agents, read_on=PRICES_READ_ON):
    prices = {"prices": {"readOn": read_on}} if read_on else {}
    return {
        **prices,
        "agents": [
            {"name": name, "role": role, "pass": pass_id, "dollars": dollars}
            for name, role, pass_id, dollars in agents
        ],
    }


def test_pass_dollars_are_the_tests_passes_the_control_ran(compare):
    treatment = cost_report(
        ("reading pass a", "reading", "a", 30.0),
        ("tests pass a", "tests", "a", 2.0),
        ("tests pass b", "tests", "b", 3.0),
        ("tests pass c", "tests", "c", 9.0),
    )
    control = cost_report(
        ("tests pass a", "tests", "a", 6.0),
        ("tests pass b", "tests", "b", 9.0),
    )

    dollars = compare.pass_dollars(treatment, control)

    assert dollars == {
        "treatment": 5.0,
        "control": 15.0,
        "below": pytest.approx(2 / 3),
    }


def test_a_pass_only_the_control_ran_is_no_saving(compare):
    treatment = cost_report(
        ("reading pass b", "reading", "b", 30.0),
        ("tests pass a", "tests", "a", 2.0),
    )
    control = cost_report(
        ("tests pass a", "tests", "a", 6.0),
        ("tests pass b", "tests", "b", 9.0),
        ("tests pass c", "tests", "c", 9.0),
    )

    with pytest.raises(compare.MissingPassesError, match=r"tests pass b, c"):
        compare.pass_dollars(treatment, control)


MEETS_EVERY_CRITERION = {
    "pins agree": 0.85,
    "warnings above the control": 0.20,
    "more inaccurate notes in ten": 1,
    "pass dollars below the control": 0.60,
}


def test_the_verdict_holds_when_every_criterion_holds(compare):
    assert compare.verdict(MEETS_EVERY_CRITERION)["holds"] is True


@pytest.mark.parametrize(
    ("criterion", "value"),
    [
        ("pins agree", 0.84),
        ("warnings above the control", 0.21),
        ("more inaccurate notes in ten", 1.5),
        ("pass dollars below the control", 0.59),
        ("pins agree", None),
    ],
)
def test_the_verdict_fails_when_any_criterion_fails(compare, criterion, value):
    measures = dict(MEETS_EVERY_CRITERION, **{criterion: value})

    judged = compare.verdict(measures)

    assert judged["holds"] is False
    assert [c["name"] for c in judged["criteria"] if not c["holds"]] == [
        criterion
    ]


def test_warnings_above_the_control_rise_from_a_floor_of_one(compare):
    assert compare.warnings_rise(treatment=1, control=0) == 1.0
    assert compare.warnings_rise(treatment=0, control=0) == 0.0
    assert compare.warnings_rise(treatment=6, control=5) == pytest.approx(0.2)


def test_more_inaccurate_notes_in_ten_compares_the_rates(compare):
    counted = {
        "treatment": {"scored": 10, "inaccurate": 3},
        "control": {"scored": 10, "inaccurate": 1},
    }

    assert compare.more_inaccurate_in_ten(counted) == 2


def test_the_command_writes_the_sample_and_reports_the_verdict(
    tmp_path, compare, capsys
):
    treatment = deck(tmp_path / "treatment", one_per_line())
    control = deck(tmp_path / "control", one_per_line())
    sample_dir = tmp_path / "sample"

    status = compare.main(
        [
            str(treatment),
            str(control),
            "--chapters",
            "engine",
            "--sample",
            str(sample_dir),
        ]
    )

    report = json.loads(capsys.readouterr().out)
    assert status == 0
    assert (sample_dir / "sample.md").exists()
    assert set(json.loads((sample_dir / "key.json").read_text())) == {
        f"S{n}" for n in range(1, 21)
    }
    assert report["measures"]["pins agree"] == 1.0
    assert report["verdict"]["holds"] is False


def test_the_command_takes_scores_and_costs_for_the_verdict(
    tmp_path, compare, capsys
):
    treatment = deck(tmp_path / "treatment", one_per_line())
    control = deck(tmp_path / "control", one_per_line())
    sample_dir = tmp_path / "sample"
    compared = [str(treatment), str(control), "--chapters", "engine"]
    compare.main([*compared, "--sample", str(sample_dir)])
    capsys.readouterr()
    key = json.loads((sample_dir / "key.json").read_text())
    scores = sample_dir / "scores.json"
    scores.write_text(
        json.dumps(
            {label: {"accurate": "yes", "beyondTheCode": True} for label in key}
        )
    )
    costs = []
    for name, dollars in (("treatment", 3.0), ("control", 10.0)):
        cost = tmp_path / f"{name}-cost.json"
        cost.write_text(json.dumps(cost_report(("t", "tests", "a", dollars))))
        costs.append(str(cost))

    status = compare.main(
        [*compared, "--scores", str(scores), "--cost", *costs]
    )

    report = json.loads(capsys.readouterr().out)
    assert status == 0
    assert report["verdict"]["holds"] is True


@pytest.mark.parametrize(
    ("treatment_date", "control_date", "described"),
    [
        (
            "2026-12-30",
            "2026-12-06",
            (
                "the treatment's prices were read on 2026-12-30",
                "the control's prices were read on 2026-12-06",
            ),
        ),
        (
            "2026-12-30",
            None,
            (
                "the treatment's prices were read on 2026-12-30",
                "the control's report has no price date",
            ),
        ),
        (
            None,
            None,
            (
                "the treatment's report has no price date",
                "the control's report has no price date",
            ),
        ),
    ],
)
def test_costs_at_different_or_undated_prices_are_refused_before_any_work(
    tmp_path, compare, capsys, treatment_date, control_date, described
):
    treatment = deck(tmp_path / "treatment", one_per_line())
    control = deck(tmp_path / "control", one_per_line())
    sample_dir = tmp_path / "sample"
    costs = []
    for name, read_on in (
        ("treatment", treatment_date),
        ("control", control_date),
    ):
        cost = tmp_path / f"{name}-cost.json"
        cost.write_text(
            json.dumps(cost_report(("t", "tests", "a", 3.0), read_on=read_on))
        )
        costs.append(str(cost))

    status = compare.main(
        [
            str(treatment),
            str(control),
            "--chapters",
            "engine",
            "--sample",
            str(sample_dir),
            "--cost",
            *costs,
        ]
    )

    printed = capsys.readouterr()
    assert status == 2
    assert printed.out == ""
    for part in ("compare_passes.py: ", *described, "Run build_cost.py again"):
        assert part in printed.err
    assert not sample_dir.exists()


def test_a_treatment_cost_without_a_control_pass_is_refused_before_any_work(
    tmp_path, compare, capsys
):
    treatment = deck(tmp_path / "treatment", one_per_line())
    control = deck(tmp_path / "control", one_per_line())
    sample_dir = tmp_path / "sample"
    treatment_cost = tmp_path / "treatment-cost.json"
    treatment_cost.write_text(json.dumps(cost_report()))
    control_cost = tmp_path / "control-cost.json"
    control_cost.write_text(json.dumps(cost_report(("t", "tests", "a", 10.0))))

    status = compare.main(
        [
            str(treatment),
            str(control),
            "--chapters",
            "engine",
            "--sample",
            str(sample_dir),
            "--cost",
            str(treatment_cost),
            str(control_cost),
        ]
    )

    printed = capsys.readouterr()
    assert status == 2
    assert printed.out == ""
    assert "the treatment's report has no tests pass a" in printed.err
    assert not sample_dir.exists()


def test_the_sample_shows_what_a_passages_lines_removed_beside_what_they_added(
    tmp_path, compare
):
    (tmp_path / "head").mkdir()
    (tmp_path / "head/a.rs").write_text("one\nTWO\nthree\nfour\nfive\n")
    diff = {
        "a.rs": {
            "status": "modified",
            "add": 1,
            "del": 1,
            "hunks": [
                {"o": 1, "n": 1, "l": [" one", "-two", "+TWO", " three"]}
            ],
        }
    }
    deck = compare.Deck(tmp_path, {}, diff)
    passage = {"file": "a.rs", "start": 2, "end": 5}

    assert compare.code_of(deck, passage) == (
        "    2- two",
        "    2+ TWO",
        "    3  three",
        "    4  four",
        "    5  five",
    )


def test_a_pin_is_shown_with_what_its_risk_says(tmp_path, compare):
    risk = {"id": "engine-r1", "level": "high", "text": "A slot is held."}
    deck = compare.Deck(
        tmp_path, {"design": {}, "chapters": [{"risks": [risk]}]}, {}
    )

    assert deck.said_of("engine-r1") == "A slot is held."
