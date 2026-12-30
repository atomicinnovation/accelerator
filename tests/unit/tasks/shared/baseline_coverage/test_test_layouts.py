import pytest

from tasks.shared.baseline_coverage.test_layouts import (
    LaneWithoutLayout,
    NoKnownLayout,
    TestFile,
    UnfitTestIdentity,
    repository_test_layouts,
)
from tasks.shared.ci_timing.baseline_inventory import (
    INVENTORY_FILE_NAME,
    escaped_field,
    read_inventory,
)
from tasks.shared.ci_timing.lanes import LANE_RUNNERS
from tasks.shared.paths import MEASUREMENTS_RELATIVE, REPO_ROOT
from tests.unit.tasks.shared.baseline_coverage.histories import LATER
from tests.unit.tasks.shared.baseline_coverage.inventories import (
    playwright_identity,
    reference,
)

PYTEST_LANES = (
    "test:unit:tasks",
    "test:unit:vcs",
    "test:unit:frontend-licenses",
    "test:integration:dev",
    "test:integration:entrypoint",
    "test:integration:tasks",
    "test:integration:release-guard",
    "test:integration:skill-invocation",
    "test:integration:eval-fixtures",
    "test:integration:evals",
    "test:integration:hooks",
    "test:integration:research",
    "test:integration:conformance",
    "test:integration:deny",
    "test:integration:pup",
)
PLAYWRIGHT_LANES = ("test:e2e:visualiser", "test:e2e:visualiser:docker")
LANES_WITH_NO_KNOWN_LAYOUT = (
    "test:unit:design-automation",
    "test:integration:design-automation",
    "test:integration:fixture-size",
    "test:integration:measure",
    "test:unit:cli",
    "test:unit:visualiser",
    "test:integration:visualiser",
)
DECIDED_LAYOUTS = {
    **dict.fromkeys(PYTEST_LANES, "pytest"),
    "test:unit:frontend": "Vitest",
    **dict.fromkeys(PLAYWRIGHT_LANES, "Playwright"),
    **dict.fromkeys(LANES_WITH_NO_KNOWN_LAYOUT, NoKnownLayout()),
}


def _lookup(leaf, identity):
    return repository_test_layouts().lookup(
        reference(f"{leaf}|ubuntu|{escaped_field(identity)}"), LATER
    )


@pytest.mark.parametrize("lane", PYTEST_LANES)
def test_a_pytest_identity_names_its_file_from_the_repository_root(lane):
    assert _lookup(lane, "tests/unit/test_a.py::test_a[a::b > c]") == TestFile(
        "tests/unit/test_a.py"
    )


def test_a_vitest_identity_names_its_file_under_the_frontend():
    assert _lookup(
        "test:unit:frontend", "src/a.test.ts > a suite > it::works"
    ) == TestFile("cli/visualiser/frontend/src/a.test.ts")


@pytest.mark.parametrize(
    ("lane", "identity", "spec"),
    [
        (
            "test:e2e:visualiser",
            playwright_identity(
                "[chromium]", "e2e/cross-refs.spec.ts", "a", "b"
            ),
            "cli/visualiser/frontend/e2e/cross-refs.spec.ts",
        ),
        (
            "test:e2e:visualiser:docker",
            playwright_identity(
                "[visual-regression]",
                "tests/visual-regression/tokens.spec.ts",
                "c",
            ),
            "cli/visualiser/frontend/tests/visual-regression/tokens.spec.ts",
        ),
    ],
    ids=PLAYWRIGHT_LANES,
)
def test_a_playwright_identity_names_its_spec_under_the_frontend(
    lane, identity, spec
):
    assert _lookup(lane, identity) == TestFile(spec)


@pytest.mark.parametrize("lane", PLAYWRIGHT_LANES)
def test_a_playwright_identity_with_no_title_does_not_fit(lane):
    assert _lookup(
        lane, playwright_identity("[chromium]", "e2e/a.spec.ts")
    ) == UnfitTestIdentity(
        "Playwright", lane, "it names no project, spec and title"
    )


@pytest.mark.parametrize(
    ("layout", "lane", "identity", "reason"),
    [
        ("pytest", "test:unit:tasks", "tests/test_a.py", "it holds no '::'"),
        ("Vitest", "test:unit:frontend", "src/a.test.ts", "it holds no '>'"),
    ],
    ids=["pytest", "Vitest"],
)
def test_an_identity_with_no_separator_does_not_fit(
    layout, lane, identity, reason
):
    assert _lookup(lane, identity) == UnfitTestIdentity(layout, lane, reason)


@pytest.mark.parametrize("lane", LANES_WITH_NO_KNOWN_LAYOUT)
def test_a_lane_with_no_known_layout_has_an_unknown_test_layout(lane):
    assert _lookup(lane, "a::b > c") == LaneWithoutLayout(lane)


def test_a_lane_absent_from_the_table_has_an_unknown_test_layout():
    assert _lookup("test:unit:no-such-lane", "a::b") == LaneWithoutLayout(
        "test:unit:no-such-lane"
    )


def test_every_lane_runner_has_a_layout_decision():
    decided = repository_test_layouts().by_lane

    assert sorted(set(LANE_RUNNERS) - set(decided)) == []


def test_every_layout_decision_is_for_a_lane_runner():
    decided = repository_test_layouts().by_lane

    assert sorted(set(decided) - set(LANE_RUNNERS)) == []


def test_each_lane_has_its_decided_test_layout():
    decided = repository_test_layouts().by_lane

    assert {
        lane: layout if isinstance(layout, NoKnownLayout) else layout.name
        for lane, layout in decided.items()
    } == DECIDED_LAYOUTS


def test_every_inventory_identity_in_a_lane_with_a_layout_fits_it():
    inventory = read_inventory(
        REPO_ROOT / MEASUREMENTS_RELATIVE / INVENTORY_FILE_NAME
    )
    layouts = repository_test_layouts()

    lookups = [
        layouts.lookup(sourced.reference, LATER)
        for sourced in inventory.references()
    ]

    assert [
        lookup for lookup in lookups if isinstance(lookup, UnfitTestIdentity)
    ] == []
