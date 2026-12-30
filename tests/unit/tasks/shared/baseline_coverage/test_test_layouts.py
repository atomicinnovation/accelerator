import pytest

from tasks.shared.baseline_coverage.test_layouts import (
    LaneWithoutLayout,
    NoKnownLayout,
    TestFile,
    TestFileNotLocatable,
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
from tests.unit.tasks.shared.baseline_coverage.histories import (
    LATER,
    FakeHistory,
    FakeTree,
    workspace_files,
)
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
LIBTEST_LANES = ("test:unit:visualiser", "test:integration:visualiser")
LANES_WITH_NO_KNOWN_LAYOUT = (
    "test:unit:design-automation",
    "test:integration:design-automation",
    "test:integration:fixture-size",
    "test:integration:measure",
)
DECIDED_LAYOUTS = {
    **dict.fromkeys(PYTEST_LANES, "pytest"),
    "test:unit:frontend": "Vitest",
    **dict.fromkeys(PLAYWRIGHT_LANES, "Playwright"),
    "test:unit:cli": "nextest",
    **dict.fromkeys(LIBTEST_LANES, "libtest"),
    **dict.fromkeys(LANES_WITH_NO_KNOWN_LAYOUT, NoKnownLayout()),
}


NEXTEST_LANE = "test:unit:cli"
WORKSPACE = workspace_files(
    {
        "accelerator": "launcher",
        "accelerator-work": "work-cli",
        "accelerator-corpus": "corpus-cli",
    }
)
SOURCE_NAMING_T = "fn t() {}"
LIBRARY_TEST = "accelerator config_command::core::context::tests::t"
LIBRARY_TEST_CANDIDATES = (
    "cli/launcher/src/lib.rs",
    "cli/launcher/src/config_command.rs",
    "cli/launcher/src/config_command/mod.rs",
    "cli/launcher/src/config_command/core.rs",
    "cli/launcher/src/config_command/core/mod.rs",
    "cli/launcher/src/config_command/core/context.rs",
    "cli/launcher/src/config_command/core/context/mod.rs",
    "cli/launcher/src/config_command/core/context/tests.rs",
    "cli/launcher/src/config_command/core/context/tests/mod.rs",
)


def _history_before_later(files):
    return FakeHistory(parents={LATER: ()}, trees={LATER: FakeTree(files)})


def _lookup_among(sources, identity):
    history = _history_before_later(
        {**WORKSPACE, **dict.fromkeys(sources, SOURCE_NAMING_T)}
    )
    return _lookup(NEXTEST_LANE, identity, history)


def _lookup(leaf, identity, history=None):
    history = history or _history_before_later({})
    return repository_test_layouts(history).lookup(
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


@pytest.mark.parametrize("deepest", range(1, len(LIBRARY_TEST_CANDIDATES) + 1))
def test_a_library_tests_file_is_the_deepest_module_file_the_tree_holds(
    deepest,
):
    held = LIBRARY_TEST_CANDIDATES[:deepest]

    assert _lookup_among(held, LIBRARY_TEST) == TestFile(held[-1])


def test_a_file_beside_the_module_path_does_not_hold_the_test():
    assert _lookup_among(
        [
            "cli/launcher/src/lib.rs",
            "cli/launcher/src/config_command/core/get.rs",
            "cli/launcher/src/context.rs",
            "cli/launcher/src/config_command/core/context/tests/t.rs",
        ],
        LIBRARY_TEST,
    ) == TestFile("cli/launcher/src/lib.rs")


@pytest.mark.parametrize(
    ("identity", "held", "file"),
    [
        (
            "accelerator-work::bin/accelerator-work sync::t",
            ["src/lib.rs", "src/main.rs", "src/sync.rs"],
            "src/sync.rs",
        ),
        (
            "accelerator-work::bin/accelerator-work sync::t",
            ["src/lib.rs", "src/main.rs"],
            "src/main.rs",
        ),
        (
            "accelerator-work::bin/tidy t",
            ["src/main.rs", "src/bin/tidy.rs"],
            "src/bin/tidy.rs",
        ),
        (
            "accelerator-work::bin/tidy sync::t",
            ["src/main.rs", "src/bin/tidy.rs", "src/bin/sync.rs"],
            "src/bin/sync.rs",
        ),
        (
            "accelerator-work::bin/tidy sync::t",
            [
                "src/main.rs",
                "src/bin/tidy/main.rs",
                "src/bin/tidy/sync/mod.rs",
            ],
            "src/bin/tidy/sync/mod.rs",
        ),
    ],
    ids=[
        "a module beside main.rs",
        "main.rs",
        "a file in src/bin over main.rs",
        "a module beside a file in src/bin",
        "a module beside a directory's main.rs",
    ],
)
def test_a_binary_tests_file_is_found_across_its_roots(identity, held, file):
    assert _lookup_among(
        [f"cli/work-cli/{path}" for path in held], identity
    ) == TestFile(f"cli/work-cli/{file}")


@pytest.mark.parametrize(
    ("identity", "held", "file"),
    [
        (
            "accelerator-work::cli_show t",
            [
                "cli/work-cli/src/lib.rs",
                "cli/work-cli/tests/cli_list.rs",
                "cli/work-cli/tests/cli_show.rs",
            ],
            "cli/work-cli/tests/cli_show.rs",
        ),
        (
            "accelerator-corpus::adr_goldens m::t",
            [
                "cli/corpus-cli/tests/adr_goldens.rs",
                "cli/corpus-cli/tests/m.rs",
            ],
            "cli/corpus-cli/tests/m.rs",
        ),
        (
            "accelerator-corpus::adr_goldens m::t",
            [
                "cli/corpus-cli/tests/adr_goldens/main.rs",
                "cli/corpus-cli/tests/adr_goldens/m.rs",
            ],
            "cli/corpus-cli/tests/adr_goldens/m.rs",
        ),
    ],
    ids=[
        "its root",
        "a module beside its root",
        "a module in its directory",
    ],
)
def test_an_integration_tests_file_sits_beside_its_root(identity, held, file):
    assert _lookup_among(held, identity) == TestFile(file)


@pytest.mark.parametrize(
    ("identity", "held", "file"),
    [
        (
            "accelerator-work::bin/tidy sync::t",
            ["src/main.rs", "src/bin/tidy.rs", "src/sync.rs"],
            "src/bin/tidy.rs",
        ),
        (
            "accelerator-work::bin/tidy sync::t",
            ["src/bin/tidy/main.rs", "src/bin/sync.rs"],
            "src/bin/tidy/main.rs",
        ),
        (
            "accelerator-work::cli_show m::t",
            ["tests/cli_show/main.rs", "tests/m.rs"],
            "tests/cli_show/main.rs",
        ),
    ],
    ids=[
        "a module of src/main.rs",
        "a binary beside its directory",
        "an integration test beside its directory",
    ],
)
def test_a_module_file_of_another_target_does_not_hold_the_test(
    identity, held, file
):
    assert _lookup_among(
        [f"cli/work-cli/{path}" for path in held], identity
    ) == TestFile(f"cli/work-cli/{file}")


def test_an_inline_module_is_not_taken_for_a_neighbouring_targets_file():
    neighbour = "cli/work-cli/tests/credentials.rs"
    history = _history_before_later(
        {
            **WORKSPACE,
            "cli/work-cli/tests/consent.rs": "mod credentials { fn t() {} }",
            neighbour: "fn other() {}",
        }
    )

    assert _lookup(
        NEXTEST_LANE, "accelerator-work::consent credentials::t", history
    ) == TestFileNotLocatable(
        "nextest",
        NEXTEST_LANE,
        f"{neighbour}, the deepest of the test's files that the parent tree "
        "holds, does not name t",
    )


def test_every_root_is_searched_when_the_tree_holds_none_of_them():
    assert _lookup_among(
        ["cli/work-cli/src/sync.rs"], "accelerator-work::bin/tidy sync::t"
    ) == TestFile("cli/work-cli/src/sync.rs")


@pytest.mark.parametrize(
    ("identity", "reason"),
    [
        ("a_test_with_no_binary", "it names no binary and test"),
        (
            "accelerator::example/demo t",
            "'accelerator::example/demo' is no library, binary or "
            "integration test",
        ),
        (
            "no-such-crate a::b",
            "no-such-crate names no crate of the parent tree's cli/ workspace, "
            "so the recorded commit may be later than the one that renamed or "
            "removed the crate",
        ),
    ],
    ids=["no binary", "another kind of target", "no such crate"],
)
def test_a_nextest_identity_that_does_not_fit(identity, reason):
    assert _lookup_among(
        ["cli/launcher/src/lib.rs"], identity
    ) == UnfitTestIdentity("nextest", NEXTEST_LANE, reason)


def test_a_test_whose_module_file_was_already_deleted_cannot_be_located():
    history = _history_before_later(
        {**WORKSPACE, "cli/launcher/src/lib.rs": "mod other;"}
    )

    assert _lookup(
        NEXTEST_LANE, "accelerator foo::tests::t", history
    ) == TestFileNotLocatable(
        "nextest",
        NEXTEST_LANE,
        "cli/launcher/src/lib.rs, the deepest of the test's files that the "
        "parent tree holds, does not name t",
    )


def test_a_nextest_test_file_in_an_unreadable_workspace_cannot_be_located():
    assert _lookup(NEXTEST_LANE, LIBRARY_TEST) == TestFileNotLocatable(
        "nextest", NEXTEST_LANE, "the parent tree holds no cli/Cargo.toml"
    )


def test_a_nextest_test_file_the_tree_does_not_hold_cannot_be_located():
    assert _lookup_among(
        ["cli/launcher/src/main.rs"], LIBRARY_TEST
    ) == TestFileNotLocatable(
        "nextest",
        NEXTEST_LANE,
        "the parent tree holds none of " + ", ".join(LIBRARY_TEST_CANDIDATES),
    )


def test_a_lane_whose_identities_name_their_files_reads_no_tree():
    history = _history_before_later({})

    assert _lookup(
        "test:unit:tasks", "tests/test_a.py::test_a", history
    ) == TestFile("tests/test_a.py")
    assert history.trees_asked == []


@pytest.mark.parametrize("lane", LIBTEST_LANES)
@pytest.mark.parametrize(
    ("identity", "held", "file"),
    [
        (
            "src/lib.rs activity_feed::tests::t",
            ["src/lib.rs", "src/activity_feed.rs"],
            "src/activity_feed.rs",
        ),
        (
            "src/lib.rs activity_feed::tests::t",
            ["src/lib.rs", "src/main.rs"],
            "src/lib.rs",
        ),
        (
            "src/lib.rs orchestration::state::tests::t",
            ["src/lib.rs", "src/orchestration/mod.rs"],
            "src/orchestration/mod.rs",
        ),
        (
            "tests/api_docs.rs t",
            ["src/lib.rs", "tests/api_docs.rs"],
            "tests/api_docs.rs",
        ),
        (
            "tests/api_docs.rs common::t",
            ["tests/api_docs.rs", "tests/common/mod.rs"],
            "tests/common/mod.rs",
        ),
    ],
    ids=[
        "a module of the library",
        "the library's root",
        "a module's directory",
        "an integration test",
        "a module of an integration test",
    ],
)
def test_a_libtest_tests_file_is_the_deepest_module_file_the_tree_holds(
    lane, identity, held, file
):
    history = _history_before_later(
        {f"cli/visualiser/server/{path}": SOURCE_NAMING_T for path in held}
    )

    assert _lookup(lane, identity, history) == TestFile(
        f"cli/visualiser/server/{file}"
    )


@pytest.mark.parametrize(
    ("identity", "reason"),
    [
        ("a_test_with_no_root", "it names no root file and test"),
        ("src/lib.rs", "it names no root file and test"),
        ("src/lib activity_feed::t", "'src/lib' is no Rust source file"),
    ],
    ids=["no root file", "no test", "a root file that is not Rust"],
)
def test_a_libtest_identity_that_does_not_fit(identity, reason):
    lane = "test:unit:visualiser"

    assert _lookup(lane, identity) == UnfitTestIdentity("libtest", lane, reason)


def test_a_libtest_test_file_the_tree_does_not_hold_cannot_be_located():
    lane = "test:unit:visualiser"

    assert _lookup(lane, "src/lib.rs activity_feed::t") == TestFileNotLocatable(
        "libtest",
        lane,
        "the parent tree holds none of cli/visualiser/server/src/lib.rs, "
        "cli/visualiser/server/src/activity_feed.rs, "
        "cli/visualiser/server/src/activity_feed/mod.rs",
    )


@pytest.mark.parametrize("lane", LIBTEST_LANES)
def test_a_libtest_test_whose_module_file_was_already_deleted_cannot_be_located(
    lane,
):
    root = "cli/visualiser/server/src/lib.rs"
    history = _history_before_later({root: "mod other;"})

    assert _lookup(
        lane, "src/lib.rs activity_feed::t", history
    ) == TestFileNotLocatable(
        "libtest",
        lane,
        f"{root}, the deepest of the test's files that the parent tree "
        "holds, does not name t",
    )


def test_a_commits_tree_is_read_once_for_all_its_rust_lanes():
    history = _history_before_later(
        {
            **WORKSPACE,
            "cli/launcher/src/lib.rs": SOURCE_NAMING_T,
            "cli/visualiser/server/src/lib.rs": SOURCE_NAMING_T,
        }
    )
    layouts = repository_test_layouts(history)

    for lane, identity in (
        (NEXTEST_LANE, "accelerator t"),
        *((lane, "src/lib.rs t") for lane in LIBTEST_LANES),
    ):
        assert isinstance(
            layouts.lookup(
                reference(f"{lane}|ubuntu|{escaped_field(identity)}"), LATER
            ),
            TestFile,
        )

    assert history.trees_asked == [LATER]


def test_a_commits_tree_and_workspace_are_read_once_for_all_its_tests():
    history = _history_before_later(
        {**WORKSPACE, "cli/launcher/src/lib.rs": ""}
    )
    layouts = repository_test_layouts(history)

    for test in ("a", "b"):
        layouts.lookup(
            reference(f"{NEXTEST_LANE}|ubuntu|accelerator%20{test}"), LATER
        )

    assert history.trees_asked == [LATER]
    assert sorted(history.trees[LATER].texts_asked) == sorted(
        [*WORKSPACE, "cli/launcher/src/lib.rs"]
    )


def test_each_commits_tests_are_looked_up_in_its_own_parent_tree():
    later_still = "f" * 40
    root = "cli/launcher/src/lib.rs"
    module = "cli/launcher/src/foo.rs"
    history = FakeHistory(
        parents={LATER: (), later_still: (LATER,)},
        trees={
            LATER: FakeTree({**WORKSPACE, root: SOURCE_NAMING_T}),
            later_still: FakeTree(
                {**WORKSPACE, root: "mod foo;", module: SOURCE_NAMING_T}
            ),
        },
    )
    layouts = repository_test_layouts(history)
    test = reference(f"{NEXTEST_LANE}|ubuntu|accelerator%20foo::t")

    assert [
        layouts.lookup(test, commit) for commit in (LATER, later_still)
    ] == [
        TestFile(root),
        TestFile(module),
    ]


@pytest.mark.parametrize("lane", LANES_WITH_NO_KNOWN_LAYOUT)
def test_a_lane_with_no_known_layout_has_an_unknown_test_layout(lane):
    assert _lookup(lane, "a::b > c") == LaneWithoutLayout(lane)


def test_a_lane_absent_from_the_table_has_an_unknown_test_layout():
    assert _lookup("test:unit:no-such-lane", "a::b") == LaneWithoutLayout(
        "test:unit:no-such-lane"
    )


def test_every_lane_runner_has_a_layout_decision():
    decided = repository_test_layouts(_history_before_later({})).by_lane

    undecided = sorted(set(LANE_RUNNERS) - set(decided))
    assert not undecided, (
        f"lanes with no test layout decision: {undecided}; give each a "
        f"layout, or NoKnownLayout, in "
        f"tasks/shared/baseline_coverage/test_layouts.py"
    )


def test_every_layout_decision_is_for_a_lane_runner():
    decided = repository_test_layouts(_history_before_later({})).by_lane

    assert sorted(set(decided) - set(LANE_RUNNERS)) == []


def test_each_lane_has_its_decided_test_layout():
    decided = repository_test_layouts(_history_before_later({})).by_lane

    assert {
        lane: layout if isinstance(layout, NoKnownLayout) else layout.name
        for lane, layout in decided.items()
    } == DECIDED_LAYOUTS


def test_every_inventory_identity_in_a_lane_with_a_layout_fits_it():
    inventory = read_inventory(
        REPO_ROOT / MEASUREMENTS_RELATIVE / INVENTORY_FILE_NAME
    )
    layouts = repository_test_layouts(_history_before_later({}))

    lookups = [
        layouts.lookup(sourced.reference, LATER)
        for sourced in inventory.references()
    ]

    assert [
        lookup for lookup in lookups if isinstance(lookup, UnfitTestIdentity)
    ] == []
