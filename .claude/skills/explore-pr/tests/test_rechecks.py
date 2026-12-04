import json

ADDRESSED = {
    "target": "finding:R1-01",
    "outcome": "addressed",
    "said": "The wait is now bounded by the deadline.",
    "head": "h2",
}


def assembled(tmp_path, script, rechecks=None):
    (tmp_path / "content").mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / "data/diff.json").write_text("{}")
    (tmp_path / "explore.json").write_text(json.dumps({"pr": {"number": 1}}))
    if rechecks is not None:
        (tmp_path / "content/rechecks.json").write_text(json.dumps(rechecks))
    return script("build").assemble(tmp_path)


def test_the_page_carries_what_each_re_check_found(tmp_path, script):
    model, _ = assembled(tmp_path, script, [ADDRESSED])

    assert model["rechecks"] == [ADDRESSED]


def test_a_workspace_never_re_checked_carries_none(tmp_path, script):
    model, faults = assembled(tmp_path, script)

    assert model["rechecks"] == []
    assert not [fault for fault in faults if "rechecks" in str(fault)]


def test_a_re_check_with_an_outcome_the_page_cannot_show_is_left_out(
    tmp_path, script
):
    model, faults = assembled(
        tmp_path, script, [ADDRESSED | {"outcome": "mostly"}]
    )

    assert model["rechecks"] == []
    assert any(
        "rechecks.json" in str(fault) and "mostly" in str(fault)
        for fault in faults
    )


def test_a_re_check_that_names_no_head_is_left_out(tmp_path, script):
    without_head = {key: ADDRESSED[key] for key in ADDRESSED if key != "head"}

    model, faults = assembled(tmp_path, script, [without_head])

    assert model["rechecks"] == []
    assert any("has no head" in str(fault) for fault in faults)
