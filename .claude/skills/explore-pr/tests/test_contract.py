import json
import shutil
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
CONTRACT = SKILL / "reference/contract"
SCHEMAS = ("chapter", "files", "ledger")
EXAMPLE = CONTRACT / "chapter.example.json"
PLAN_DECK = Path(__file__).resolve().parent / "fixtures/plan-deck"
JSON_SCHEMA_2020_12 = "https://json-schema.org/draft/2020-12/schema"
FIGURE = "#/$defs/figure"
JSON_TYPES = {str: "string", int: "integer", dict: "object", list: "array"}
SHAPES_OUTSIDE_THE_CONTRACT = {
    "finding",
    "accepted risk",
    "re-check",
    "article section",
    "prose block",
    "figure block",
    "code block",
    "aside block",
    "answer",
    "cite",
}
SHAPES_IN_THE_CONTRACT = {
    "passage": ("chapter", ("passage",)),
    "read passage": ("chapter", ("essential", "supporting", "routine")),
    "bulk passage": ("chapter", ("bulk",)),
    "span": ("chapter", ("span",)),
    "finding check": ("chapter", ("findingCheck",)),
    "observation": ("chapter", ("observation",)),
    "check": ("chapter", ("check",)),
    "focus": ("chapter", ("focus",)),
    "ledger row": ("ledger", ("row",)),
    "file summary": ("files", ("file",)),
}
NEEDS_OF_WEIGHT = {
    "essential": ("carries", "why", "anchor"),
    "supporting": ("note", "anchor"),
    "routine": ("anchor",),
}


def schema(name):
    return json.loads((CONTRACT / f"{name}.schema.json").read_text())


def defined(document, name):
    return document["$defs"][name]


def resolved(document, reference):
    node = document
    for part in reference.removeprefix("#/").split("/"):
        node = node[part]
    return node


def enumerated_fields(document, node, collection=None, seen=None):
    seen = set() if seen is None else seen
    if isinstance(node, list):
        for each in node:
            yield from enumerated_fields(document, each, collection, seen)
        return
    if not isinstance(node, dict):
        return
    reference = node.get("$ref")
    if reference == FIGURE:
        return
    if reference and (reference, collection) not in seen:
        seen.add((reference, collection))
        yield from enumerated_fields(
            document, resolved(document, reference), collection, seen
        )
    for field, property_schema in node.get("properties", {}).items():
        if "enum" in property_schema:
            yield collection, field, property_schema["enum"]
        yield from enumerated_fields(document, property_schema, field, seen)
    for key in ("items", "oneOf", "anyOf", "allOf", "then", "else"):
        if key in node:
            yield from enumerated_fields(document, node[key], collection, seen)


def allowed_by_the_build(build, collection, field):
    if collection is None and field == "risk":
        return build.RISK_TIERS
    return build.vocabulary_of(collection or "", field)


def every_enumeration():
    return [
        (name, collection, field, values)
        for name in SCHEMAS
        for collection, field, values in enumerated_fields(
            schema(name), schema(name)
        )
    ]


def figure_kinds_the_build_accepts(build):
    drawn_by_the_kit = build.prepared_by_the_kit([])["kinds"]
    return sorted([*build.FIGURE_KINDS, *drawn_by_the_kit])


def references_in(node):
    if isinstance(node, dict):
        if "$ref" in node:
            yield node["$ref"]
        for child in node.values():
            yield from references_in(child)
    elif isinstance(node, list):
        for child in node:
            yield from references_in(child)


def passage_branches():
    chapter = schema("chapter")
    branches = [
        resolved(chapter, each["$ref"])
        for each in defined(chapter, "passage")["oneOf"]
    ]
    return {
        branch["properties"]["weight"]["const"]: branch for branch in branches
    }


def properties_of(name, definition):
    shared = defined(schema(name), "passage") if name == "chapter" else {}
    return {
        **shared.get("properties", {}),
        **definition.get("properties", {}),
    }


def test_every_enumerated_value_in_the_schemas_is_the_builds(script):
    build = script("build")

    found = every_enumeration()

    assert found
    for name, collection, field, values in found:
        expected = allowed_by_the_build(build, collection, field)
        assert expected is not None, (name, collection, field)
        assert values == list(expected), (name, collection, field)


def test_every_vocabulary_the_build_holds_a_contract_field_to_is_enumerated(
    script,
):
    build = script("build")
    found = every_enumeration()
    collections = {collection for _, collection, _, _ in found}
    enumerated = {(collection, field) for _, collection, field, _ in found}

    expected = {key for key in build.VOCABULARY if key[0] in collections}

    assert expected - enumerated == set()
    assert ("passages", "weight") in enumerated
    assert ("claim", "kind") in enumerated


def test_the_figure_kinds_in_the_schema_are_those_the_build_accepts(script):
    figure = defined(schema("chapter"), "figure")

    kinds = figure["properties"]["kind"]["enum"]

    assert sorted(kinds) == figure_kinds_the_build_accepts(script("build"))
    assert "draw-<kind>" in figure["properties"]["kind"]["description"]


def test_every_field_the_build_requires_is_required_in_the_schemas(script):
    required = script("build").REQUIRED

    assert set(required) == (
        set(SHAPES_IN_THE_CONTRACT) | SHAPES_OUTSIDE_THE_CONTRACT
    )
    for shape, (name, definitions) in SHAPES_IN_THE_CONTRACT.items():
        document = schema(name)
        for definition_name in definitions:
            definition = defined(document, definition_name)
            declared = properties_of(name, definition)
            for field, kind in required[shape].items():
                where = (shape, definition_name, field)
                typed = declared[field]
                if "$ref" in typed:
                    typed = resolved(document, typed["$ref"])
                assert field in definition.get("required", []), where
                assert typed["type"] == JSON_TYPES[kind], where


def test_each_weight_requires_what_the_build_asks_of_it(script):
    build = script("build")
    branches = passage_branches()

    assert sorted(branches) == sorted(build.WEIGHTS)
    for weight, needs in NEEDS_OF_WEIGHT.items():
        assert set(needs) <= set(branches[weight]["required"]), weight
    said = branches["routine"]["not"]["anyOf"]
    assert sorted(each["required"][0] for each in said) == sorted(
        build.SAYS_NOTHING
    )
    assert (
        "anchor"
        in defined(schema("chapter"), "span")["dependentRequired"]["start"]
    )


def test_the_word_budgets_in_the_schemas_are_the_builds(script):
    budgets = script("build").WORD_BUDGETS

    in_the_schema = {
        weight: branch["x-maxWords"]
        for weight, branch in passage_branches().items()
    }

    assert in_the_schema == budgets


def claim_branches():
    chapter = schema("chapter")
    return {
        branch["properties"]["kind"]["const"]: branch
        for branch in defined(chapter, "claim")["oneOf"]
    }


def bare_claim(build, kind, evidence):
    passage = {"id": "x-b1", "weight": "bulk", "spans": [{"file": "a.md"}]}
    passage["claim"] = {"kind": kind, **evidence}
    nothing = build.Evidence(
        diff={}, commits=[], ci={}, decision_log=None, decisions=[]
    )
    return " ".join(map(str, build.claim_problems(passage, nothing)))


def test_each_claim_kind_needs_the_evidence_the_build_asks_for(script):
    build = script("build")
    branches = claim_branches()

    assert sorted(branches) == sorted(build.CLAIMS)
    for kind, branch in branches.items():
        evidence = [field for field in branch["required"] if field != "kind"]
        given = {
            field: branch["properties"][field]["examples"][0]
            for field in evidence
        }
        assert all(
            field in bare_claim(build, kind, {}) for field in evidence
        ), kind
        assert "names no" not in bare_claim(build, kind, given), kind


def test_the_schemas_are_well_formed_json_schema_in_their_essentials():
    for name in SCHEMAS:
        document = schema(name)

        assert document["$schema"] == JSON_SCHEMA_2020_12, name
        assert document["description"], name
        for reference in references_in(document):
            assert reference.startswith("#/"), (name, reference)
            assert resolved(document, reference), (name, reference)


def test_a_passage_allows_fields_the_schema_does_not_name():
    chapter = schema("chapter")
    passage_shapes = [defined(chapter, "passage"), *passage_branches().values()]

    assert all(
        each.get("additionalProperties", True) is not False
        for each in passage_shapes
    )


def test_a_chapter_may_carry_decisions_it_does_not_declare():
    chapter = schema("chapter")
    carries = defined(chapter, "passage")["properties"]["carries"]

    assert "decisions" not in chapter["required"]
    assert "design.json" in carries["description"]
    assert "design.json" in chapter["properties"]["decisions"]["description"]


def test_a_pending_chapter_may_be_a_stub_of_what_the_build_keeps_of_it(
    script,
):
    chapter = schema("chapter")
    stub = defined(chapter, "pending")

    assert "passages" not in chapter["required"]
    assert chapter["anyOf"] == [
        {"required": ["passages"]},
        {"$ref": "#/$defs/pending"},
    ]
    assert stub["propertyNames"]["enum"] == list(
        script("build").PLACEHOLDER_FIELDS
    )
    assert set(chapter["required"]) <= set(stub["propertyNames"]["enum"])
    assert "pending" in stub["description"]


def test_a_test_passage_may_declare_a_family():
    family = defined(schema("chapter"), "passage")["properties"]["family"]

    assert family["type"] == "boolean"
    assert "the build verifies" in family["description"]


def test_a_family_may_be_summarised_with_its_values_quoted():
    passage = defined(schema("chapter"), "passage")["properties"]
    summary = defined(schema("chapter"), "familySummary")

    assert passage["familySummary"] == {"$ref": "#/$defs/familySummary"}
    assert set(summary["properties"]) == {"outcomes", "columns", "byTest"}
    assert "backticks" in summary["description"]
    assert "by its tokens" in summary["description"]


def test_the_chapter_gives_the_rules_a_pass_holds_to():
    rules = schema("chapter")["description"]

    for rule in (
        "design",
        "deletion test",
        "question",
        "figure",
        "one term",
        "anchor",
    ):
        assert rule in rules.lower(), rule


def example():
    return json.loads(EXAMPLE.read_text())


def is_in_tests(passage):
    return passage.get("file", "").startswith("tests/")


def fixture_deck_with_the_example(root):
    shutil.copytree(PLAN_DECK, root)
    chapter = example()
    named = {
        span["file"]
        for passage in chapter["passages"]
        for span in passage.get("spans", [passage])
    }
    replaced = root / f"content/chapter-{chapter['id']}.json"
    for path in (root / "content").glob("chapter-*.json"):
        other = json.loads(path.read_text())
        unnamed = [
            passage
            for passage in other.get("passages", [])
            if not named.intersection(
                span["file"] for span in passage.get("spans", [passage])
            )
        ]
        if path == replaced:
            first_test = next(
                k for k, p in enumerate(chapter["passages"]) if is_in_tests(p)
            )
            chapter["passages"][first_test:first_test] = [
                p for p in unnamed if is_in_tests(p)
            ]
            chapter["passages"][:0] = [p for p in unnamed if not is_in_tests(p)]
        else:
            other["passages"] = unnamed
            path.write_text(json.dumps(other))
    replaced.write_text(json.dumps(chapter))
    findings = [
        {
            "id": check["id"],
            "severity": "minor",
            "lenses": ["correctness"],
            "file": None,
            "kind": "general",
            "title": "A finding the example checks",
            "summary": "Raised in review.",
        }
        for check in chapter["findingChecks"]
    ]
    (root / "content/findings.json").write_text(json.dumps(findings))
    return root


@pytest.fixture
def built_example(tmp_path, script):
    build = script("build")
    model, remarks = build.assemble(
        fixture_deck_with_the_example(tmp_path / "deck")
    )
    return build, model, remarks


def test_the_example_builds(built_example):
    build, model, remarks = built_example

    warnings = [r for r in remarks if not isinstance(r, build.Note)]

    assert example()["id"] in [chapter["id"] for chapter in model["chapters"]]
    assert warnings == []


def test_the_examples_family_summary_quotes_only_values_its_cases_hold(
    built_example,
):
    _, model, remarks = built_example
    summarised = {
        passage["id"]
        for passage in example()["passages"]
        if passage.get("familySummary")
    }
    family = next(
        passage
        for chapter in model["chapters"]
        for passage in chapter["passages"]
        if passage["id"] in summarised
    )

    assert family["familyView"] == "outcomes"
    assert [r for r in remarks if "familySummary" in r] == []


def test_what_the_build_emits_on_a_passage_is_marked_never_to_be_written(
    built_example,
):
    _, model, _ = built_example
    written = {passage["id"]: passage for passage in example()["passages"]}
    described = defined(schema("chapter"), "passage")["properties"]

    emitted = {
        field
        for chapter in model["chapters"]
        for passage in chapter["passages"]
        if passage["id"] in written
        for field in set(passage) - set(written[passage["id"]])
    }

    assert {"owns", "number"} <= emitted
    for field in emitted:
        assert described.get(field, {}).get("readOnly") is True, field


def test_what_the_build_emits_on_a_declared_item_is_marked_never_to_be_written(
    built_example,
):
    _, model, _ = built_example
    written = example()
    built = next(c for c in model["chapters"] if c["id"] == written["id"])

    for collection, definition in (
        ("abstractions", "abstraction"),
        ("invariants", "invariant"),
    ):
        described = defined(schema("chapter"), definition)["properties"]
        emitted = {
            field
            for item, given in zip(
                built[collection], written[collection], strict=True
            )
            for field in set(item) - set(given)
        }
        assert "pinnedIn" in emitted
        for field in emitted:
            assert described.get(field, {}).get("readOnly") is True, field


def test_the_example_shows_what_a_pass_writes(script):
    chapter = example()
    passages = chapter["passages"]
    declared = {each["id"] for each in chapter.get("decisions", [])}

    weights = {passage.get("weight", "essential") for passage in passages}
    carried = {c for passage in passages for c in passage.get("carries", [])}

    assert weights == set(script("build").WEIGHTS)
    assert any(p.get("pins") and p.get("family") is True for p in passages)
    assert any(c.startswith("d-") and c not in declared for c in carried)
    assert chapter["findingChecks"]
    assert chapter["observations"]


def test_what_a_pass_reads_is_a_third_of_what_it_read():
    read_before = sum(
        (SKILL / path).stat().st_size
        for path in (
            "reference/content-model.md",
            "examples/chapter-version-claims.json",
        )
    )

    read_now = sum(path.stat().st_size for path in CONTRACT.iterdir())

    assert read_now <= read_before / 3


def test_the_contract_stands_on_its_own():
    for path in CONTRACT.iterdir():
        text = path.read_text()

        assert "content-model" not in text, path.name
        assert 'See \\"' not in text, path.name
