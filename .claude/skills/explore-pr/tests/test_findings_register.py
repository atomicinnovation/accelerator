import json

DIFF = {
    "src/services.rs": {
        "status": "added",
        "add": 10,
        "del": 0,
        "hunks": [{"o": 0, "n": 1, "l": [f"+line {n}" for n in range(10)]}],
    },
    "src/main.rs": {
        "status": "added",
        "add": 4,
        "del": 0,
        "hunks": [{"o": 0, "n": 1, "l": [f"+line {n}" for n in range(4)]}],
    },
}


def prior(finding_id, **fields):
    return {
        "id": finding_id,
        "severity": "minor",
        "lenses": ["correctness"],
        "summary": f"Finding {finding_id}.",
        "file": "src/services.rs",
        "start": 2,
        "end": 4,
        "kind": "comment",
        **fields,
    }


LEADER = prior(
    "R1-07",
    severity="major",
    kind="inline",
    title="A ticket re-presented after a pool change joins afresh",
    lenses=["correctness", "architecture"],
)
MEMBER = prior(
    "R1-20",
    lenses=["code-quality"],
    start=3,
    end=3,
    summary="A re-presented ticket joins afresh.",
    duplicateOf="R1-07",
)
APART = prior("R1-44", lenses=["architecture"], file="src/main.rs")
REVIEW = [LEADER, MEMBER, APART]


def chapter(**fields):
    return {"id": "claims", "title": "Claims", "passages": [], **fields}


def register(script, findings=REVIEW, chapters=()):
    return script("build").findings_register(findings, list(chapters), {}, DIFF)


def ids(registered):
    return [finding["id"] for finding in registered["findings"]]


def named(registered, finding_id):
    return next(f for f in registered["findings"] if f["id"] == finding_id)


def about(warnings, *fragments):
    return [w for w in warnings if all(f in w for f in fragments)]


def assembled(root, script, chapters=(), **content):
    (root / "content").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "data/diff.json").write_text(json.dumps(DIFF))
    (root / "explore.json").write_text(json.dumps({"pr": {"number": 1}}))
    (root / "content/findings.json").write_text(json.dumps(REVIEW))
    for item in chapters:
        (root / f"content/chapter-{item['id']}.json").write_text(
            json.dumps(item)
        )
    for name, value in content.items():
        (root / f"content/{name}.json").write_text(json.dumps(value))
    return script("build").assemble(root)


def test_a_cluster_is_shown_as_its_leader_with_every_member_s_lenses_and_place(
    script,
):
    registered = register(script)

    assert ids(registered) == ["R1-07", "R1-44"]
    leader = named(registered, "R1-07")
    assert leader["lenses"] == ["correctness", "architecture", "code-quality"]
    assert leader["duplicates"] == [
        {
            "id": "R1-20",
            "lenses": ["code-quality"],
            "file": "src/services.rs",
            "start": 3,
            "end": 3,
            "severity": "minor",
            "summary": "A re-presented ticket joins afresh.",
        }
    ]


def test_a_member_s_id_leads_to_its_leader(script):
    assert register(script)["aliases"] == {"R1-20": "R1-07"}


def test_a_member_s_verdict_is_renamed_to_its_leader_s_target(script):
    assert register(script)["renames"] == {"finding:R1-20": "finding:R1-07"}


def test_a_finding_check_may_name_a_duplicate_the_review_did_not(script):
    check = {"id": "R1-44", "duplicateOf": "R1-07"}

    registered = register(script, chapters=[chapter(findingChecks=[check])])

    assert ids(registered) == ["R1-07"]
    assert [d["id"] for d in named(registered, "R1-07")["duplicates"]] == [
        "R1-20",
        "R1-44",
    ]
    assert registered["aliases"]["R1-44"] == "R1-07"


def test_a_duplicate_of_no_prior_finding_is_a_warning(script):
    check = {"id": "R1-44", "duplicateOf": "R9-01"}

    registered = register(script, chapters=[chapter(findingChecks=[check])])

    assert about(
        registered["warnings"],
        "finding check R1-44: duplicateOf names R9-01, "
        "which is not a prior finding",
    )
    assert "R1-44" in ids(registered)


def test_a_duplicate_of_an_observation_is_a_warning(script):
    seen = {"id": "P-claims-01", "severity": "minor", "summary": "Seen."}
    check = {"id": "R1-44", "duplicateOf": "P-claims-01"}

    registered = register(
        script,
        chapters=[chapter(observations=[seen], findingChecks=[check])],
    )

    assert about(
        registered["warnings"],
        "duplicateOf names P-claims-01, which is not a prior finding",
    )
    assert "R1-44" in ids(registered)


def test_a_cycle_of_duplicates_is_a_warning_and_leaves_the_findings_apart(
    script,
):
    circular = [
        dict(LEADER, duplicateOf="R1-20"),
        MEMBER,
        APART,
    ]

    registered = register(script, findings=circular)

    assert about(
        registered["warnings"],
        "findings R1-07, R1-20: duplicateOf makes a cycle; left apart",
    )
    assert ids(registered) == ["R1-07", "R1-20", "R1-44"]
    assert registered["aliases"] == {}


def test_finding_checks_on_one_cluster_that_disagree_are_noted(script):
    checks = [
        {"id": "R1-07", "verdict": "confirmed", "triage": "fix-now"},
        {"id": "R1-20", "verdict": "partly", "triage": "drop"},
    ]

    registered = register(script, chapters=[chapter(findingChecks=checks)])

    (noted,) = about(registered["warnings"], "R1-07", "R1-20", "disagree")
    assert type(noted).__name__ == "Note"


def test_finding_checks_on_one_cluster_that_agree_raise_nothing(script):
    checks = [
        {"id": "R1-07", "verdict": "confirmed", "triage": "fix-now"},
        {"id": "R1-20", "verdict": "confirmed", "triage": "fix-now"},
    ]

    registered = register(script, chapters=[chapter(findingChecks=checks)])

    assert about(registered["warnings"], "disagree") == []


def test_a_cited_member_id_is_known(tmp_path, script):
    passage = {
        "id": "claims-p1",
        "file": "src/services.rs",
        "start": 2,
        "end": 4,
        "findings": ["R1-20"],
    }

    _, warnings = assembled(tmp_path, script, [chapter(passages=[passage])])

    assert about(warnings, "unknown finding") == []


RECHECK = {"outcome": "open", "said": "Still joins.", "head": "h2"}


def test_a_re_check_of_a_member_is_a_re_check_of_its_leader(tmp_path, script):
    rechecks = [{"target": "finding:R1-20", **RECHECK}]

    model, _ = assembled(tmp_path, script, rechecks=rechecks)

    assert [r["target"] for r in model["rechecks"]] == ["finding:R1-07"]


def test_a_re_check_of_the_leader_stands_over_one_of_a_member(tmp_path, script):
    rechecks = [
        {"target": "finding:R1-20", **RECHECK},
        {"target": "finding:R1-07", **RECHECK, "said": "Of the leader."},
    ]

    model, _ = assembled(tmp_path, script, rechecks=rechecks)

    leaders = [r for r in model["rechecks"] if r["target"] == "finding:R1-07"]
    assert [r["said"] for r in leaders] == ["Of the leader."]
