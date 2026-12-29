import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, get_args

import pytest

from tasks.shared.baseline_inventory.choices import (
    CHOICES_FILE_NAME,
    CHOICES_FORMAT_VERSION,
    LeftOutReason,
    Merged,
    MisreadIdentity,
    NotMerged,
    RecordedChoices,
    TimeSpan,
    parse_choices,
    read_choices,
)
from tasks.shared.baseline_inventory.errors import (
    IncompleteRecordedChoicesError,
    UnreadableRecordedChoicesError,
)
from tasks.shared.paths import MEASUREMENTS_RELATIVE, REPO_ROOT
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    CONTENDING_RUN,
    IMPROVEMENT_COMMIT,
    LEFT_OUT_MACOS_5_CPUS,
    LEFT_OUT_RED,
    MAIN_RUN,
    MARKER_COMMIT,
    OPENING_MARKER,
    PULL_REQUEST_RUN,
    RUNTIME_PIN_GUARD_RUN,
    UNMERGED_MARKER,
    api_read,
    choices_document,
    ci_run_read,
    merged_marker,
    misread_identity,
    run_ancestry,
    unmerged_marker,
)

SOURCE = Path(CHOICES_FILE_NAME)
COMMITTED_CHOICES = REPO_ROOT / MEASUREMENTS_RELATIVE / CHOICES_FILE_NAME
OTHER_MARKER_COMMIT = "e" * 40


def _parsed(document: dict[str, Any]) -> RecordedChoices:
    return parse_choices(json.dumps(document), source=SOURCE)


def _incomplete(**overrides: Any) -> str:
    with pytest.raises(IncompleteRecordedChoicesError) as refused:
        _parsed(choices_document(**overrides))
    return str(refused.value)


def _unreadable(**overrides: Any) -> str:
    with pytest.raises(UnreadableRecordedChoicesError) as refused:
        _parsed(choices_document(**overrides))
    return str(refused.value)


class TestAFullDocument:
    def test_it_round_trips(self):
        choices = _parsed(choices_document())

        assert parse_choices(choices.model_dump_json(), source=SOURCE) == (
            choices
        )

    def test_every_choice_is_read(self):
        choices = _parsed(choices_document())

        assert choices.window_opening.opening_run == MAIN_RUN
        assert choices.window_opening.opening_marker == OPENING_MARKER
        assert choices.the_set == (MAIN_RUN, PULL_REQUEST_RUN)
        assert [(run.run, run.reason) for run in choices.runs_left_out] == [
            (LEFT_OUT_MACOS_5_CPUS, LeftOutReason.DOES_NOT_QUALIFY),
            (LEFT_OUT_RED, LeftOutReason.DOES_NOT_QUALIFY),
        ]
        assert choices.runtime_pin_guard_run == RUNTIME_PIN_GUARD_RUN
        assert choices.listing.taken_at == datetime(
            2026, 12, 21, 9, 31, 30, tzinfo=UTC
        )
        assert choices.listing.files == ("main-runs-1",)
        assert choices.listing.contending_workflows == ("ci-experiment.yml",)
        assert choices.first_improvement_merge is not None
        assert choices.first_improvement_merge.commit == IMPROVEMENT_COMMIT
        assert choices.children_checked.items == ("PP-1015", "PP-1029")
        [improvement] = choices.children_checked.improvements
        assert (improvement.item, improvement.number) == ("PP-1015", 3)
        assert improvement.pull_request == 260
        assert [
            (read.requests_made, read.counted_by, read.fetched)
            for read in choices.api_reads
        ] == [(2, "pages", None), (30, "tool", MAIN_RUN), (3, "tool", "999/1")]
        assert choices.api_reads[1].span == TimeSpan(
            started_at=datetime(2026, 12, 21, 9, 32, tzinfo=UTC),
            ended_at=datetime(2026, 12, 21, 9, 33, tzinfo=UTC),
        )
        assert choices.pull_request_evidence[0].pull_request == 250
        assert choices.contract_bugs[0].lane.leaf == "test:unit:tasks"
        assert [(run.run, run.kind) for run in choices.contending_runs] == [
            (CONTENDING_RUN, "probe")
        ]
        assert [marker.merge for marker in choices.ancestry_markers] == [
            Merged(
                commit=MARKER_COMMIT,
                merged_at=datetime(2026, 12, 10, 12, tzinfo=UTC),
            ),
            NotMerged(checked_at=datetime(2026, 12, 21, 9, 30, tzinfo=UTC)),
        ]
        assert [
            containment.contained
            for ancestry in choices.ancestry
            for containment in ancestry.contains
        ] == [True, False, True, False]

    def test_no_improvement_merged_yet_is_read(self):
        choices = _parsed(choices_document(first_improvement_merge=None))

        assert choices.first_improvement_merge is None

    def test_it_is_read_from_its_file(self, tmp_path):
        path = tmp_path / CHOICES_FILE_NAME
        path.write_text(json.dumps(choices_document()))

        assert read_choices(path) == _parsed(choices_document())

    def test_the_committed_choices_are_readable(self):
        assert isinstance(read_choices(COMMITTED_CHOICES), RecordedChoices)


class TestAnUnreadableDocument:
    @pytest.mark.parametrize("version", [1, 2, 4])
    def test_another_format_version_is_refused(self, version):
        assert "format_version" in _unreadable(format_version=version)

    def test_the_format_version_admits_only_the_current_one(self):
        annotation = RecordedChoices.model_fields["format_version"].annotation

        assert get_args(annotation) == (CHOICES_FORMAT_VERSION,) == (3,)

    def test_choices_recording_no_misread_identities_are_refused(self):
        document = choices_document()
        del document["misread_identities"]

        with pytest.raises(UnreadableRecordedChoicesError) as refused:
            _parsed(document)

        assert "misread_identities" in str(refused.value)

    def test_a_symbolic_revision_for_a_commit_is_refused(self):
        markers = [merged_marker(OPENING_MARKER, "main")]

        assert "commit" in _unreadable(ancestry_markers=markers)

    def test_every_unreadable_field_is_named_at_once_one_per_line(self):
        message = _unreadable(
            repository=7,
            ancestry_markers=[merged_marker(OPENING_MARKER, "main")],
            listing={"files": ["main-runs-1"], "contending_workflows": []},
        )

        lines = message.splitlines()
        for location in (
            "repository: ",
            "ancestry_markers.0.merge.merged.commit: ",
            "listing.taken_at: ",
        ):
            assert any(line.strip().startswith(location) for line in lines), (
                location
            )

    @pytest.mark.parametrize(
        "span",
        [
            {
                "started_at": "2026-12-21T09:31:00Z",
                "ended_at": "2026-12-21T09:30:59Z",
            }
        ],
    )
    def test_a_read_that_ends_before_it_starts_is_refused(self, span):
        read = api_read("pull request 250") | {"span": span}

        assert "api_reads.0.span" in _unreadable(api_reads=[read])

    def test_a_span_that_ends_before_it_starts_is_refused_alone(self):
        with pytest.raises(ValueError, match="ends before it starts"):
            TimeSpan(
                started_at=datetime(2026, 12, 21, 9, 31, tzinfo=UTC),
                ended_at=datetime(2026, 12, 21, 9, 30, tzinfo=UTC),
            )

    def test_a_span_whose_ends_are_equal_is_accepted(self):
        at = datetime(2026, 12, 21, 9, 31, tzinfo=UTC)

        assert TimeSpan(started_at=at, ended_at=at).ended_at == at

    def test_a_negative_request_count_is_refused(self):
        read = api_read("pull request 250", requests_made=-1)

        assert "requests_made" in _unreadable(api_reads=[read])

    @pytest.mark.parametrize(
        "left_out",
        [
            {"run": LEFT_OUT_RED, "reason": "it was red"},
            {"run": LEFT_OUT_RED},
            {"run": LEFT_OUT_RED, "window_rule": "it was red"},
        ],
        ids=["an unknown reason", "no reason", "a v1 window rule"],
    )
    def test_a_run_left_out_for_no_known_reason_is_refused(self, left_out):
        assert "runs_left_out.0" in _unreadable(runs_left_out=[left_out])

    def test_the_refusal_names_the_source_and_a_remedy(self):
        message = _unreadable(format_version=1)

        assert message.startswith(str(SOURCE))
        assert "correct the recorded choices" in message

    def test_the_remedy_follows_the_problems_on_a_line_of_its_own(self):
        message = _unreadable(format_version=1)

        assert message.splitlines()[-1].startswith(
            "correct the recorded choices"
        )

    def test_a_missing_file_is_refused_naming_it(self, tmp_path):
        path = tmp_path / CHOICES_FILE_NAME

        with pytest.raises(UnreadableRecordedChoicesError) as refused:
            read_choices(path)

        assert str(path) in str(refused.value)
        assert (
            "; record the choices at that path or name their file with "
            "--choices" in str(refused.value)
        )


class TestTheReasonsARunIsLeftOut:
    def test_exactly_the_five_window_rules_are_window_rules(self):
        assert {
            reason for reason in LeftOutReason if reason.is_window_rule
        } == {
            LeftOutReason.BEFORE_OPENING_MARKER,
            LeftOutReason.AFTER_FIRST_IMPROVEMENT_MERGE,
            LeftOutReason.AFTER_THE_CUT_OFF,
            LeftOutReason.EXPERIMENT_BRANCH,
            LeftOutReason.PULL_REQUEST_NAMES_AN_IMPROVEMENT,
        }

    def test_a_run_whose_head_its_pull_request_lost_has_a_reason_of_its_own(
        self,
    ):
        reason = LeftOutReason("unverifiable-pull-request-head")

        assert reason is LeftOutReason.UNVERIFIABLE_PULL_REQUEST_HEAD
        assert not reason.is_window_rule


class TestAnIncompleteDocument:
    def test_a_run_both_in_the_set_and_left_out_is_refused(self):
        left_out = [{"run": MAIN_RUN, "reason": "after-the-cut-off"}]

        assert MAIN_RUN in _incomplete(runs_left_out=left_out)

    @pytest.mark.parametrize(
        ("repeated", "named"),
        [
            (MAIN_RUN, {"the_set": [MAIN_RUN, PULL_REQUEST_RUN, MAIN_RUN]}),
            (
                LEFT_OUT_RED,
                {
                    "runs_left_out": [
                        {"run": LEFT_OUT_RED, "reason": "does-not-qualify"},
                        {"run": LEFT_OUT_RED, "reason": "does-not-qualify"},
                    ]
                },
            ),
            (
                RUNTIME_PIN_GUARD_RUN,
                {
                    "runs_left_out": [
                        {
                            "run": RUNTIME_PIN_GUARD_RUN,
                            "reason": "superseded-scheduled-run",
                        }
                    ]
                },
            ),
            (MAIN_RUN, {"runtime_pin_guard_run": MAIN_RUN}),
        ],
        ids=[
            "twice in the set",
            "left out twice",
            "the guard run left out",
            "the guard run in the set",
        ],
    )
    def test_a_run_named_twice_is_refused_naming_it(self, repeated, named):
        message = _incomplete(**named)

        assert f"run {repeated} is named more than once" in message
        assert "; record it once" in message

    @pytest.mark.parametrize(
        "named",
        [
            {
                "pull_request_evidence": [
                    {
                        "run": "999/1",
                        "pull_request": 1,
                        "evidence": "PR #1 merged",
                    }
                ]
            },
            {
                "contract_fixes": [
                    {
                        "commit": MARKER_COMMIT,
                        "caused_by": "999/1",
                        "summary": "a fix",
                    }
                ]
            },
            {
                "contract_bugs": [
                    {
                        "bug": "PP-1",
                        "run": "999/1",
                        "lane": {"leaf": "test:unit:tasks", "os": "ubuntu"},
                        "summary": "a bug",
                    }
                ]
            },
        ],
        ids=["pull-request evidence", "contract fix", "contract bug"],
    )
    def test_any_other_run_in_no_list_is_refused(self, named):
        assert "999/1" in _incomplete(**named)

    def test_a_succeeded_fetch_of_a_run_in_no_list_is_refused(self):
        reads = [ci_run_read("999/1")]

        message = _incomplete(api_reads=reads)

        assert "999/1" in message
        assert "; record the run" in message

    @pytest.mark.parametrize(
        "fetched",
        [MAIN_RUN, LEFT_OUT_RED, RUNTIME_PIN_GUARD_RUN],
        ids=["in the set", "left out", "the scheduled run"],
    )
    def test_a_succeeded_fetch_of_a_listed_run_is_accepted(self, fetched):
        choices = _parsed(choices_document(api_reads=[ci_run_read(fetched)]))

        assert choices.api_reads[0].fetched == fetched

    def test_a_failed_fetch_of_a_run_in_no_list_is_accepted(self):
        reads = [ci_run_read("999/1", outcome="failed")]

        assert _parsed(choices_document(api_reads=reads)).api_reads

    def test_a_contract_fix_whose_commit_is_no_merged_marker_is_refused(self):
        fixes = [
            {
                "commit": "c" * 40,
                "caused_by": LEFT_OUT_RED,
                "summary": "name the runner",
            }
        ]

        message = _incomplete(contract_fixes=fixes)

        assert "c" * 40 in message
        assert "name the runner" in message

    def test_an_unmerged_marker_recorded_as_contained_is_refused(self):
        ancestry = choices_document()["ancestry"]
        ancestry[1]["contains"][1]["contained"] = True

        message = _incomplete(ancestry=ancestry)

        assert PULL_REQUEST_RUN in message
        assert UNMERGED_MARKER in message

    def test_a_set_run_recording_no_containment_of_a_marker_is_refused(self):
        ancestry = choices_document()["ancestry"]
        ancestry[1]["contains"] = ancestry[1]["contains"][:1]

        message = _incomplete(ancestry=ancestry)

        assert PULL_REQUEST_RUN in message
        assert UNMERGED_MARKER in message

    def test_a_run_in_the_set_with_no_ancestry_is_refused(self):
        ancestry = choices_document()["ancestry"][:1]

        message = _incomplete(ancestry=ancestry)

        assert PULL_REQUEST_RUN in message
        assert "; record" in message

    def test_ancestry_naming_an_unknown_marker_is_refused(self):
        ancestry = choices_document()["ancestry"]
        ancestry[1]["contains"].append({"marker": "PP-9999", "contained": True})

        message = _incomplete(ancestry=ancestry)

        assert PULL_REQUEST_RUN in message
        assert "PP-9999" in message

    @pytest.mark.parametrize(
        ("opening_run", "opening_marker", "named"),
        [
            (MAIN_RUN, "PP-9999", "PP-9999"),
            (MAIN_RUN, UNMERGED_MARKER, UNMERGED_MARKER),
            ("999/1", OPENING_MARKER, "999/1"),
        ],
        ids=[
            "an unlisted marker",
            "an unmerged marker",
            "a run in no list",
        ],
    )
    def test_a_window_opened_by_what_the_choices_do_not_hold_is_refused(
        self, opening_run, opening_marker, named
    ):
        window_opening = {
            "opening_run": opening_run,
            "opening_marker": opening_marker,
        }

        assert named in _incomplete(window_opening=window_opening)

    def test_a_run_left_out_before_the_marker_with_no_ancestry_is_refused(
        self,
    ):
        left_out = [{"run": LEFT_OUT_RED, "reason": "before-opening-marker"}]

        message = _incomplete(runs_left_out=left_out)

        assert LEFT_OUT_RED in message
        assert OPENING_MARKER in message

    def test_a_run_left_out_before_the_marker_not_recording_it_is_refused(
        self,
    ):
        left_out = [{"run": LEFT_OUT_RED, "reason": "before-opening-marker"}]
        ancestry = [
            *choices_document()["ancestry"],
            {
                "run": LEFT_OUT_RED,
                "recorded_at": "2026-12-21T09:42:00Z",
                "contains": [{"marker": UNMERGED_MARKER, "contained": False}],
            },
        ]

        message = _incomplete(runs_left_out=left_out, ancestry=ancestry)

        assert LEFT_OUT_RED in message
        assert OPENING_MARKER in message

    def test_a_run_left_out_before_the_marker_recording_it_is_accepted(self):
        left_out = [{"run": LEFT_OUT_RED, "reason": "before-opening-marker"}]
        ancestry = [
            *choices_document()["ancestry"],
            run_ancestry(
                LEFT_OUT_RED,
                "2026-12-21T09:42:00Z",
                contains_the_opening_marker=False,
            ),
        ]

        choices = _parsed(
            choices_document(runs_left_out=left_out, ancestry=ancestry)
        )

        assert choices.runs_left_out[0].reason is (
            LeftOutReason.BEFORE_OPENING_MARKER
        )

    def test_a_second_merged_marker_may_be_a_contract_fix(self):
        markers = [
            merged_marker(OPENING_MARKER, MARKER_COMMIT),
            merged_marker("PP-1046", OTHER_MARKER_COMMIT),
            unmerged_marker(UNMERGED_MARKER),
        ]
        fixes = [
            {
                "commit": OTHER_MARKER_COMMIT,
                "caused_by": LEFT_OUT_RED,
                "summary": "name the runner",
            }
        ]
        ancestry = [
            {
                **entry,
                "contains": [
                    *entry["contains"],
                    {"marker": "PP-1046", "contained": True},
                ],
            }
            for entry in choices_document()["ancestry"]
        ]

        choices = _parsed(
            choices_document(
                ancestry_markers=markers,
                contract_fixes=fixes,
                ancestry=ancestry,
            )
        )

        assert choices.contract_fixes[0].commit == OTHER_MARKER_COMMIT


DAMAGED = "styles.test.ts > deleted \ufffd\ufffd\ufffd red"


def _misread(as_read: str, as_ran: str) -> str:
    return _unreadable(
        misread_identities=[misread_identity(as_read=as_read, as_ran=as_ran)]
    )


class TestAMisreadIdentity:
    def test_it_is_read_with_the_identity_that_ran(self):
        choices = _parsed(
            choices_document(misread_identities=[misread_identity()])
        )

        [misread] = choices.misread_identities
        assert misread == MisreadIdentity.model_validate_json(
            json.dumps(misread_identity())
        )
        assert (misread.run, misread.lane.leaf, misread.lane.os) == (
            MAIN_RUN,
            "test:unit:frontend",
            "ubuntu",
        )
        assert misread.as_ran == "styles.test.ts > deleted \u2192 red"

    @pytest.mark.parametrize(
        ("as_read", "as_ran"),
        [
            ("a \ufffd b \ufffd\ufffd c", "a x b \u00e9 c"),
            ("\ufffd\ufffd starts", "\u00e9 starts"),
            ("ends \ufffd\ufffd\ufffd\ufffd", "ends \U0001f600"),
            ("deleted \ufffd\ufffd red", "deleted \u2192 red"),
        ],
        ids=[
            "two damaged spans",
            "a span that opens the identity",
            "a four-byte character",
            "a character split after its second byte",
        ],
    )
    def test_any_character_at_least_as_long_as_its_span_is_accepted(
        self, as_read, as_ran
    ):
        choices = _parsed(
            choices_document(
                misread_identities=[
                    misread_identity(as_read=as_read, as_ran=as_ran)
                ]
            )
        )

        assert choices.misread_identities[0].as_ran == as_ran

    def test_an_identity_with_no_replacement_character_is_refused(self):
        message = _misread("deleted -> red", "deleted \u2192 red")

        assert "misread_identities.0" in message
        assert "holds no U+FFFD" in message
        assert "; record only an identity" in message

    @pytest.mark.parametrize(
        "as_ran",
        [
            "styles.test.ts > added \u2192 red",
            "styles.test.ts > deleted \u2192 red!",
            "styles.test.ts > deleted\u2192 red",
        ],
        ids=["a changed word", "an added character", "a dropped space"],
    )
    def test_an_identity_that_ran_differing_outside_the_damage_is_refused(
        self, as_ran
    ):
        message = _misread(DAMAGED, as_ran)

        assert "differs from as_read outside its U+FFFD spans" in message
        assert "; record as as_ran the identity" in message

    @pytest.mark.parametrize(
        "as_ran",
        [
            "styles.test.ts > deleted  red",
            "styles.test.ts > deleted ab red",
        ],
        ids=["nothing where the span stood", "two characters"],
    )
    def test_a_span_not_standing_for_one_character_is_refused(self, as_ran):
        message = _misread(DAMAGED, as_ran)

        assert "exactly one character in place of each U+FFFD span" in (message)

    def test_a_character_shorter_in_utf_8_than_its_span_is_refused(self):
        message = _misread("one \ufffd\ufffd\ufffd", "one a")

        assert "'a' takes 1 byte in UTF-8" in message
        assert "fewer than its span of 3 U+FFFD" in message

    def test_an_identity_that_ran_still_damaged_is_refused(self):
        message = _misread(DAMAGED, "styles.test.ts > deleted \ufffd red")

        assert "as_ran holds U+FFFD" in message

    def test_a_misread_identity_of_a_run_in_no_list_is_refused(self):
        message = _incomplete(
            misread_identities=[misread_identity(run="999/1")]
        )

        assert "misread_identities names run 999/1" in message

    def test_one_identity_corrected_twice_in_one_lane_is_refused(self):
        twice = [
            misread_identity(),
            misread_identity(as_ran="styles.test.ts > deleted \u2190 red"),
        ]

        message = _incomplete(misread_identities=twice)

        assert repr(DAMAGED) in message
        assert f"run {MAIN_RUN}" in message
        assert "; record one correction of it" in message

    def test_one_identity_corrected_in_two_lanes_is_accepted(self):
        macos = misread_identity(
            lane={"leaf": "test:unit:frontend", "os": "macos"}
        )

        choices = _parsed(
            choices_document(misread_identities=[misread_identity(), macos])
        )

        assert len(choices.misread_identities) == 2
