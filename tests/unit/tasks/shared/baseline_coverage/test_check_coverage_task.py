import shutil
from dataclasses import dataclass

import pytest
from invoke import Context, Exit

import tasks.measure as measure_module
from tasks.measure import check_coverage as check_coverage_task
from tasks.shared.baseline_coverage.coverage_document import (
    parse_coverage_document,
)
from tasks.shared.baseline_coverage.errors import (
    BaselineCommitNotHeldError,
    NoRunsNamedError,
    UnreadableLedgerError,
    UnreadableNamedCommitError,
)
from tasks.shared.baseline_coverage.gate_changes import LEDGER_FILE_NAME
from tasks.shared.ci_timing import wiring as ci_timing_wiring
from tasks.shared.ci_timing.baseline_inventory import (
    INVENTORY_FILE_NAME,
    UnreadableBaselineInventoryError,
    read_inventory,
)
from tasks.shared.ci_timing.locations import CI_COPIES_ROOT
from tasks.shared.ci_timing.record import OperatingSystem
from tasks.shared.paths import MEASUREMENTS_RELATIVE
from tests.unit.tasks.shared.baseline_coverage.saved_sets import (
    BASELINE_SET,
    CHECK_CLI,
    CLI_UNIT_TESTS,
    FAILING,
    FIRST_PASSING,
    GUARD_WORKFLOW,
    HARNESS,
    HARNESS_CHECK,
    LATER_GUARD_RUN,
    LATER_MAIN_RUN,
    LATER_PULL_REQUEST_RUN,
    LEFT_OUT_RUN,
    LINT_CHECK,
    MACOS_LEG,
    NOT_RUN_CHECK,
    RENAMED,
    REPLACEMENT,
    SECOND_PASSING,
    UBUNTU_LEG,
    SavedSet,
    cli_unit_tests,
    reference,
    saved_set,
    unit_tests_output,
    with_unit_tests_output,
    without_job,
)
from tests.unit.tasks.shared.baseline_inventory.assembly_runs import (
    LEFT_OUT_HEAD,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedRun,
    fixture_run,
)
from tests.unit.tasks.shared.build_measurement.repositories import (
    GitRepository,
    isolate,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    REPOSITORY,
    RecordedTransport,
    write_inventory,
)

UBUNTU = OperatingSystem.UBUNTU
MACOS = OperatingSystem.MACOS
NOT_HELD = "f" * 40


class _RefusingTransport(RecordedTransport):
    def get(self, endpoint, accept):
        raise AssertionError(f"the check requested {endpoint}")


@dataclass(frozen=True)
class Outcome:
    code: int
    out: str
    err: str

    def section(self, heading: str) -> list[str]:
        lines = self.out.splitlines()
        if f"{heading}: none" in lines:
            return []
        start = lines.index(f"{heading}:")
        items = []
        for line in lines[start + 1 :]:
            if not line.startswith("  "):
                break
            if not line.startswith("   "):
                items.append(line.strip())
        return items


@pytest.fixture
def refusing_transport(monkeypatch) -> None:
    monkeypatch.setattr(ci_timing_wiring, "live_transport", _RefusingTransport)


@pytest.fixture
def saved(monkeypatch, tmp_path, refusing_transport) -> SavedSet:
    isolate(monkeypatch, tmp_path)
    return saved_set(tmp_path)


def _later_pipeline_runs(
    saved: SavedSet, *, ubuntu: list[str], macos: list[str]
) -> list[SavedRun]:
    def ran(run: SavedRun) -> SavedRun:
        run = with_unit_tests_output(run, UBUNTU_LEG, ubuntu)
        return with_unit_tests_output(run, MACOS_LEG, macos)

    return [
        without_job(ran(saved.later_main_run()), HARNESS),
        ran(saved.later_pull_request_run()),
    ]


def _later_runs_since_the_gate_change(saved: SavedSet) -> list[SavedRun]:
    return [
        *_later_pipeline_runs(
            saved,
            ubuntu=unit_tests_output(
                renamed={FAILING: RENAMED, SECOND_PASSING: REPLACEMENT}
            ),
            macos=unit_tests_output(dropped=FIRST_PASSING),
        ),
        saved.later_guard_run(also_runs=["lint:cli"]),
    ]


def _gate_change_entry() -> str:
    replaced = reference(SECOND_PASSING, UBUNTU)
    replacement = reference(REPLACEMENT, UBUNTU)
    return (
        "#### lane-gate: replace a test, retire the harness, move the lint\n"
        "\n"
        "- **Gate**: the unit test lanes\n"
        "- **Replaced by**: a replacing test\n"
        "- **Baseline references removed**: none\n"
        "- **Baseline references replaced**:\n"
        f"  - {replaced} by {replacement} everywhere\n"
        "- **Lanes removed from a pipeline**: none\n"
        "- **Baseline checks removed**:\n"
        f"  - {HARNESS_CHECK} everywhere\n"
        "- **Baseline checks moved**:\n"
        f"  - {LINT_CHECK} to {GUARD_WORKFLOW} on ubuntu\n"
    )


def _malformed_entry() -> str:
    return "#### broken-gate: missing its fields\n\n- **Gate**: a gate\n"


def _record_removing(
    saved: SavedSet, *, commit: str | None = None, reference_text: str = ""
) -> str:
    commit = commit or saved.history.removing
    removed = reference_text or reference(FIRST_PASSING, MACOS)
    return (
        f"#### {commit[:12]}: remove a passing test\n\n"
        f"- **Commit**: {commit}\n"
        f"- **Baseline references removed**:\n  - {removed}\n"
        "- **Baseline references renamed**: none\n"
    )


def _renamed(saved: SavedSet) -> str:
    return f"{reference(FAILING, UBUNTU)}={saved.history.renaming}"


def _removed(saved: SavedSet, commit: str | None = None) -> str:
    return (
        f"{reference(FIRST_PASSING, MACOS)}={commit or saved.history.removing}"
    )


def _arguments(saved: SavedSet) -> dict[str, str]:
    return {
        "inventory": str(saved.inventory),
        "ledger": str(saved.ledger),
        "checkout": str(saved.history.checkout),
        "copies": str(saved.copies),
        "repository": REPOSITORY,
    }


def _check(saved: SavedSet, capsys, *runs: str, **arguments) -> Outcome:
    try:
        check_coverage_task(
            Context(), run=list(runs), **(_arguments(saved) | arguments)
        )
    except Exit as failure:
        captured = capsys.readouterr()
        return Outcome(failure.code, captured.out, captured.err)
    captured = capsys.readouterr()
    return Outcome(0, captured.out, captured.err)


def _refusal(saved: SavedSet, capsys, error, *runs, **arguments) -> Exit:
    with pytest.raises(Exit) as refusal:
        check_coverage_task(
            Context(), run=list(runs), **(_arguments(saved) | arguments)
        )
    assert refusal.value.code == 1
    assert isinstance(refusal.value.__cause__, error), refusal.value
    assert capsys.readouterr().err == "API requests: 0\n"
    return refusal.value


class TestCheckCoverageTask:
    def test_the_baseline_set_still_covers_itself(self, saved, capsys):
        outcome = _check(saved, capsys, *BASELINE_SET)

        assert outcome.code == 0
        assert outcome.out.splitlines()[:3] == [
            f"Baseline inventory: {saved.inventory}",
            f"Baseline commit: {saved.history.baseline}",
            f"Gate-change ledger: {saved.ledger}",
        ]
        assert "Coverage: holds" in outcome.out.splitlines()
        assert outcome.err == "API requests: 0\n"

    def test_with_no_checkout_named_the_working_repositorys_history_is_read(
        self, saved, capsys, monkeypatch
    ):
        monkeypatch.setattr(measure_module, "REPO_ROOT", saved.history.checkout)
        arguments = _arguments(saved)
        del arguments["checkout"]

        try:
            check_coverage_task(Context(), run=list(BASELINE_SET), **arguments)
        except Exit as failure:
            pytest.fail(f"exited {failure.code}: {capsys.readouterr().out}")

        assert "Coverage: holds" in capsys.readouterr().out.splitlines()

    def test_coverage_holds_through_every_kind_of_accounting(
        self, saved, capsys
    ):
        saved.save(*_later_runs_since_the_gate_change(saved))
        saved.write_ledger(_gate_change_entry())

        outcome = _check(
            saved,
            capsys,
            *BASELINE_SET,
            LATER_MAIN_RUN,
            LATER_PULL_REQUEST_RUN,
            LATER_GUARD_RUN,
            removed=[_removed(saved)],
            renamed=[_renamed(saved)],
            mapping=True,
        )

        assert outcome.code == 0, outcome.out
        assert "Coverage: holds" in outcome.out.splitlines()
        mapped = outcome.out[outcome.out.index("Mapping:") :]
        for accounting in (
            "still runs",
            "replaced by a gate change",
            "removed by a gate change",
            "moved by a gate change",
            "removed by a named commit",
            "renamed by a named commit",
            "not run at the baseline",
        ):
            assert f": {accounting}\n" in mapped, accounting
        assert outcome.err == "API requests: 0\n"

    def test_each_kind_of_loss_is_reported_and_exits_one(self, saved, capsys):
        saved.save(
            *_later_pipeline_runs(
                saved,
                ubuntu=unit_tests_output(renamed={FAILING: RENAMED}),
                macos=unit_tests_output(dropped=FIRST_PASSING),
            ),
            saved.later_guard_run(),
        )
        saved.write_ledger(_malformed_entry())

        outcome = _check(
            saved,
            capsys,
            LATER_MAIN_RUN,
            LATER_PULL_REQUEST_RUN,
            LATER_GUARD_RUN,
        )

        assert outcome.code == 1
        assert outcome.section("Missing references") == [
            reference(FIRST_PASSING, MACOS),
            reference(FAILING, UBUNTU),
        ]
        assert outcome.section("Missing checks") == [HARNESS_CHECK]
        assert outcome.section("Fallen lane counts") == [
            f"test:unit:tasks on macos in run {LATER_PULL_REQUEST_RUN}: "
            "2 below 3",
            f"test:unit:tasks on macos in run {LATER_MAIN_RUN}: 2 below 3",
        ]
        assert outcome.section("Malformed ledger entries")
        assert all(
            entry.startswith("Gate changes: broken-gate: missing its fields: ")
            for entry in outcome.section("Malformed ledger entries")
        )
        assert outcome.err == "API requests: 0\n"

    def test_runs_listed_apart_and_checks_not_run_leave_it_holding(
        self, saved, capsys
    ):
        outcome = _check(saved, capsys, *BASELINE_SET, LEFT_OUT_RUN)

        assert outcome.code == 0
        assert LEFT_OUT_RUN in outcome.section("Runs listed apart")
        assert NOT_RUN_CHECK in outcome.section(
            "Checks not run at the baseline"
        )
        assert "Coverage: holds" in outcome.out.splitlines()

    def test_a_run_whose_commit_is_not_held_is_apart_naming_why(
        self, saved, capsys
    ):
        outcome = _check(saved, capsys, *BASELINE_SET, LEFT_OUT_RUN)

        apart = outcome.out[outcome.out.index(f"  {LEFT_OUT_RUN}\n") :]
        assert (
            f"    the repository does not hold its commit {LEFT_OUT_HEAD}; "
            'fetch it as "Fetching pull-request heads" in tasks/README.md '
            "describes\n"
        ) in apart

    def test_a_removal_at_a_commit_not_held_is_missing_as_not_held(
        self, saved, capsys
    ):
        outcome = _check(
            saved, capsys, *BASELINE_SET, removed=[_removed(saved, NOT_HELD)]
        )

        assert outcome.code == 1
        assert outcome.section("Named commits") == [
            f"removed {reference(FIRST_PASSING, MACOS)} at {NOT_HELD}: "
            "rejected, the checkout does not hold the named commit; fetch "
            "it, or name a checkout that holds it with --checkout (argument)"
        ]
        assert reference(FIRST_PASSING, MACOS) in outcome.section(
            "Missing references"
        )

    def test_offline_with_every_copy_saved_it_makes_no_request(
        self, saved, capsys
    ):
        outcome = _check(saved, capsys, *BASELINE_SET, offline=True)

        assert outcome.code == 0
        assert outcome.err == "API requests: 0\n"

    def test_offline_a_run_with_no_copy_is_not_read(self, saved, capsys):
        outcome = _check(
            saved, capsys, *BASELINE_SET, LATER_MAIN_RUN, offline=True
        )

        assert outcome.code == 1
        [unread] = outcome.section("Runs not read")
        assert unread.startswith(f"{LATER_MAIN_RUN}: ")
        assert unread.endswith(f"preserve the copy under {saved.copies} again")
        assert outcome.err == "API requests: 0\n"

    def test_a_run_that_does_not_parse_is_not_read(self, saved, capsys):
        outcome = _check(saved, capsys, *BASELINE_SET, "not-a-run")

        assert outcome.code == 1
        [unread] = outcome.section("Runs not read")
        assert unread.startswith("not-a-run: ")
        assert outcome.err == "API requests: 0\n"

    def test_a_run_whose_job_log_is_missing_reports_its_readings(
        self, saved, capsys
    ):
        saved.save_without_the_log_of(saved.later_main_run(), CHECK_CLI)

        outcome = _check(saved, capsys, *BASELINE_SET, LATER_MAIN_RUN)

        readings = outcome.section("Readings not reported")
        assert (
            f"in {LATER_MAIN_RUN}, job {CHECK_CLI}, tasks not reported: "
            "the attempt's logs archive holds no log for the job"
        ) in readings

    def test_the_mapping_lists_every_reference_and_check_once(
        self, saved, capsys
    ):
        outcome = _check(saved, capsys, *BASELINE_SET, mapping=True)

        mapped = outcome.out[outcome.out.index("Mapping:") :].splitlines()
        heads = [
            line.split(": ")[0].strip()
            for line in mapped
            if line.startswith("    ") and not line.startswith("     ")
        ]
        assert sorted(heads) == sorted(set(heads))
        assert reference(FAILING, MACOS) in heads
        assert NOT_RUN_CHECK in heads

    def test_json_prints_the_versioned_document(self, saved, capsys):
        outcome = _check(saved, capsys, *BASELINE_SET, json=True)

        document = parse_coverage_document(outcome.out)
        assert document.schema_version == 2
        assert document.holds
        assert document.mapping is None

    def test_json_with_the_mapping_holds_both(self, saved, capsys):
        outcome = _check(saved, capsys, *BASELINE_SET, json=True, mapping=True)

        document = parse_coverage_document(outcome.out)
        assert document.mapping is not None
        assert reference(FAILING, MACOS) in {
            mapped.reference for mapped in document.mapping.references
        }

    def test_by_default_it_reads_the_committed_inventory_and_ledger(
        self, saved, capsys, monkeypatch, tmp_path
    ):
        root = tmp_path / "repository"
        measurements = root / MEASUREMENTS_RELATIVE
        measurements.mkdir(parents=True)
        write_inventory(
            read_inventory(saved.inventory), measurements / INVENTORY_FILE_NAME
        )
        shutil.copy(saved.ledger, measurements / LEDGER_FILE_NAME)
        monkeypatch.setattr(measure_module, "REPO_ROOT", root)

        outcome = _check(
            saved, capsys, *BASELINE_SET, inventory=None, ledger=None
        )

        assert outcome.code == 0
        assert outcome.out.splitlines()[0] == (
            f"Baseline inventory: {measurements / INVENTORY_FILE_NAME}"
        )
        assert f"Gate-change ledger: {measurements / LEDGER_FILE_NAME}" in (
            outcome.out.splitlines()
        )

    def test_a_recorded_removal_accounts_for_its_reference_with_no_argument(
        self, saved, capsys
    ):
        saved.save(
            *_later_pipeline_runs(
                saved,
                ubuntu=unit_tests_output(),
                macos=unit_tests_output(dropped=FIRST_PASSING),
            ),
            saved.later_guard_run(),
        )
        saved.write_ledger(records=[_record_removing(saved)])

        outcome = _check(
            saved,
            capsys,
            LATER_MAIN_RUN,
            LATER_PULL_REQUEST_RUN,
            LATER_GUARD_RUN,
            mapping=True,
        )

        assert outcome.section("Missing references") == []
        assert outcome.section("Fallen lane counts") == []
        removed = reference(FIRST_PASSING, MACOS)
        heading = f"{saved.history.removing[:12]}: remove a passing test"
        assert (
            f"    {removed}: removed by a named commit\n"
            f"      named commit: removed at {saved.history.removing}\n"
            f"      recorded in: {heading}\n"
        ) in outcome.out
        assert outcome.section("Named commits") == [
            f"removed {removed} at {saved.history.removing}: accepted "
            f"(recorded in {heading})"
        ]

    def test_a_recorded_removal_of_a_nextest_test_is_read_from_the_checkout(
        self, monkeypatch, tmp_path, refusing_transport, capsys
    ):
        kept = "accelerator config::tests::a_kept_test"
        dropped = "accelerator config::tests::a_dropped_test"
        isolate(monkeypatch, tmp_path)
        saved = saved_set(
            tmp_path, main_also_ran=[cli_unit_tests(kept, dropped)]
        )
        saved.save(
            saved.later_main_run(also_ran=[cli_unit_tests(kept)]),
            saved.later_pull_request_run(),
            saved.later_guard_run(),
        )
        removed = reference(dropped, UBUNTU, leaf=CLI_UNIT_TESTS)
        commit = saved.history.removing_from_the_launcher
        saved.write_ledger(
            records=[
                _record_removing(saved, commit=commit, reference_text=removed)
            ]
        )

        outcome = _check(
            saved,
            capsys,
            LATER_MAIN_RUN,
            LATER_PULL_REQUEST_RUN,
            LATER_GUARD_RUN,
            mapping=True,
        )

        assert outcome.section("Named commits") == [
            f"removed {removed} at {commit}: accepted "
            f"(recorded in {commit[:12]}: remove a passing test)"
        ]
        assert outcome.section("Missing references") == []
        assert outcome.section("Fallen lane counts") == []
        assert f"    {removed}: removed by a named commit\n" in outcome.out

    def test_a_malformed_record_is_listed_and_exits_one(self, saved, capsys):
        saved.write_ledger(
            records=[_record_removing(saved, commit="0123456789ab")]
        )

        outcome = _check(saved, capsys, *BASELINE_SET)

        assert outcome.code == 1
        assert [
            entry.split(": ")[0]
            for entry in outcome.section("Malformed ledger entries")
        ] == ["Ordinary removals and renames"]


class TestCheckCoverageTaskReadingOnline:
    @pytest.fixture
    def saved(self, monkeypatch, tmp_path, refusing_transport) -> SavedSet:
        isolate(monkeypatch, tmp_path)
        root = tmp_path / "repository"
        monkeypatch.setattr(measure_module, "REPO_ROOT", root)
        return saved_set(tmp_path, copies=root / CI_COPIES_ROOT)

    def test_a_complete_set_makes_no_request(self, saved, capsys):
        outcome = _check(saved, capsys, *BASELINE_SET, copies=None)

        assert outcome.code == 0
        assert outcome.err == "API requests: 0\n"

    def test_a_run_with_no_copy_is_fetched_and_counted(
        self, saved, capsys, monkeypatch
    ):
        transport = fixture_run(saved.later_main_run()).transport()
        monkeypatch.setattr(
            ci_timing_wiring, "live_transport", lambda: transport
        )

        outcome = _check(
            saved, capsys, *BASELINE_SET, LATER_MAIN_RUN, copies=None
        )

        assert outcome.code == 0, outcome.out
        assert f"{LATER_MAIN_RUN} (push to main)" in outcome.section(
            "Runs counted"
        )
        assert transport.requests
        assert outcome.err == f"API requests: {len(transport.requests)}\n"

    def test_offline_a_run_with_no_copy_names_the_fetch(self, saved, capsys):
        outcome = _check(
            saved,
            capsys,
            *BASELINE_SET,
            LATER_MAIN_RUN,
            copies=None,
            offline=True,
        )

        assert outcome.code == 1
        [unread] = outcome.section("Runs not read")
        assert unread.endswith(
            "run measure:ci-run without --offline to fetch it"
        )


class TestCheckCoverageTaskRefusals:
    def test_naming_no_run_is_refused_with_the_run_hint(self, saved, capsys):
        refusal = _refusal(saved, capsys, NoRunsNamedError)

        assert "--run <run-id>[/<attempt>]" in refusal.message

    def test_an_unreadable_inventory_is_refused(self, saved, capsys, tmp_path):
        _refusal(
            saved,
            capsys,
            UnreadableBaselineInventoryError,
            *BASELINE_SET,
            inventory=str(tmp_path / "absent.json"),
        )

    def test_an_unreadable_ledger_is_refused(self, saved, capsys, tmp_path):
        _refusal(
            saved,
            capsys,
            UnreadableLedgerError,
            *BASELINE_SET,
            ledger=str(tmp_path / "absent.md"),
        )

    def test_an_argument_conflicting_with_a_record_is_refused_naming_it(
        self, saved, capsys
    ):
        saved.write_ledger(records=[_record_removing(saved)])

        refusal = _refusal(
            saved,
            capsys,
            UnreadableNamedCommitError,
            *BASELINE_SET,
            removed=[_removed(saved, saved.history.renaming)],
        )

        assert f"{saved.history.removing[:12]}: remove a passing test" in str(
            refusal.message
        )

    def test_a_malformed_removal_is_refused(self, saved, capsys):
        _refusal(
            saved,
            capsys,
            UnreadableNamedCommitError,
            *BASELINE_SET,
            removed=["no-equals-sign"],
        )

    def test_a_baseline_commit_the_checkout_lacks_is_refused(
        self, saved, capsys, tmp_path
    ):
        elsewhere = GitRepository(tmp_path / "elsewhere")
        elsewhere.commit({"README.md": "another\n"}, "another history")

        refusal = _refusal(
            saved,
            capsys,
            BaselineCommitNotHeldError,
            *BASELINE_SET,
            checkout=str(elsewhere.root),
        )

        assert refusal.message.endswith(
            "fetch it from origin, or name a checkout that holds it with "
            "--checkout"
        )

    @pytest.mark.parametrize("flag", ["removed", "renamed"])
    def test_a_named_commit_flags_help_gives_its_quoted_form(self, flag):
        help_text = check_coverage_task.help[flag]

        assert "'<leaf>|<os>|<identity>=<full commit SHA>'" in help_text
        assert "quote it" in help_text
        assert "Repeat for several." in help_text

    def test_the_named_commit_flags_help_says_only_a_removal_lowers_a_count(
        self,
    ):
        assert (
            "lowers its lane's expected count"
            in (check_coverage_task.help["removed"])
        )
        assert (
            "its new name is not checked"
            in (check_coverage_task.help["renamed"])
        )

    def test_each_argument_has_help(self):
        assert set(check_coverage_task.help) == {
            "run",
            "removed",
            "renamed",
            "inventory",
            "ledger",
            "checkout",
            "offline",
            "copies",
            "signatures",
            "repository",
            "mapping",
            "json",
        }
