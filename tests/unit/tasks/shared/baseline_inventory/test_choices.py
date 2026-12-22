import json
from pathlib import Path
from typing import Any, get_args

import pytest

from tasks.shared.baseline_inventory.choices import (
    CHOICES_FILE_NAME,
    CHOICES_FORMAT_VERSION,
    RecordedChoices,
    parse_choices,
    read_choices,
)
from tasks.shared.baseline_inventory.errors import (
    IncompleteRecordedChoicesError,
    UnreadableRecordedChoicesError,
)
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    FIX_COMMIT,
    IMPROVEMENT_COMMIT,
    LEFT_OUT_MACOS_5_CPUS,
    LEFT_OUT_RED,
    MAIN_RUN,
    PULL_REQUEST_RUN,
    RUNTIME_PIN_GUARD_RUN,
    choices_document,
)

SOURCE = Path(CHOICES_FILE_NAME)


def _parsed(document: dict[str, Any]) -> RecordedChoices:
    return parse_choices(json.dumps(document), source=SOURCE)


class TestAFullDocument:
    def test_it_round_trips(self):
        choices = _parsed(choices_document())

        assert parse_choices(choices.model_dump_json(), source=SOURCE) == (
            choices
        )

    def test_every_choice_is_read(self):
        choices = _parsed(choices_document())

        assert choices.the_set == (MAIN_RUN, PULL_REQUEST_RUN)
        assert [run.run for run in choices.runs_left_out] == [
            LEFT_OUT_MACOS_5_CPUS,
            LEFT_OUT_RED,
        ]
        assert choices.runtime_pin_guard_run == RUNTIME_PIN_GUARD_RUN
        assert choices.first_improvement_merge is not None
        assert choices.first_improvement_merge.commit == IMPROVEMENT_COMMIT
        assert choices.children_checked.items == ("PP-1015", "PP-1029")
        assert [read.outcome for read in choices.api_reads] == [
            "succeeded",
            "failed",
        ]
        assert choices.contract_bugs[0].lane.leaf == "test:unit:tasks"
        assert choices.overlaps[0].overlapped_by[0].kind == "probe"
        assert [
            containment.contained
            for ancestry in choices.ancestry
            for containment in ancestry.contains
        ] == [True, False]

    def test_no_improvement_merged_yet_is_read(self):
        choices = _parsed(choices_document(first_improvement_merge=None))

        assert choices.first_improvement_merge is None

    def test_it_is_read_from_its_file(self, tmp_path):
        path = tmp_path / CHOICES_FILE_NAME
        path.write_text(json.dumps(choices_document()))

        assert read_choices(path) == _parsed(choices_document())


class TestAnUnreadableDocument:
    def test_another_format_version_is_refused(self):
        with pytest.raises(
            UnreadableRecordedChoicesError, match="format_version"
        ):
            _parsed(choices_document(format_version=2))

    def test_the_format_version_admits_only_the_current_one(self):
        annotation = RecordedChoices.model_fields["format_version"].annotation

        assert get_args(annotation) == (CHOICES_FORMAT_VERSION,)

    def test_a_symbolic_revision_for_a_commit_is_refused(self):
        markers = [{"name": "PP-1045", "commit": "main"}]

        with pytest.raises(UnreadableRecordedChoicesError, match="commit"):
            _parsed(choices_document(ancestry_markers=markers))

    def test_every_unreadable_field_is_named_at_once(self):
        with pytest.raises(UnreadableRecordedChoicesError) as refused:
            _parsed(
                choices_document(
                    repository=7,
                    ancestry_markers=[{"name": "PP-1045", "commit": "main"}],
                )
            )

        assert "repository: " in str(refused.value)
        assert "ancestry_markers.0.commit: " in str(refused.value)

    def test_a_missing_file_is_refused_naming_it(self, tmp_path):
        path = tmp_path / CHOICES_FILE_NAME

        with pytest.raises(UnreadableRecordedChoicesError) as refused:
            read_choices(path)

        assert str(path) in str(refused.value)
        assert (
            "; record the choices at that path or name their file with "
            "--choices" in str(refused.value)
        )

    def test_the_refusal_names_the_source_and_a_remedy(self):
        with pytest.raises(UnreadableRecordedChoicesError) as refused:
            _parsed(choices_document(format_version=2))

        message = str(refused.value)
        assert message.startswith(str(SOURCE))
        assert "; " in message


class TestAnIncompleteDocument:
    def test_a_run_both_in_the_set_and_left_out_is_refused(self):
        left_out = [{"run": MAIN_RUN, "window_rule": "outside the window"}]

        with pytest.raises(IncompleteRecordedChoicesError, match=MAIN_RUN):
            _parsed(choices_document(runs_left_out=left_out))

    @pytest.mark.parametrize(
        ("repeated", "named"),
        [
            (MAIN_RUN, {"the_set": [MAIN_RUN, PULL_REQUEST_RUN, MAIN_RUN]}),
            (
                LEFT_OUT_RED,
                {
                    "runs_left_out": [
                        {"run": LEFT_OUT_RED, "window_rule": "it was red"},
                        {"run": LEFT_OUT_RED, "window_rule": "it was red"},
                    ]
                },
            ),
            (
                RUNTIME_PIN_GUARD_RUN,
                {
                    "runs_left_out": [
                        {
                            "run": RUNTIME_PIN_GUARD_RUN,
                            "window_rule": "it is no pipeline run",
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
        with pytest.raises(IncompleteRecordedChoicesError) as refused:
            _parsed(choices_document(**named))

        assert f"run {repeated} is named more than once" in str(refused.value)
        assert "; record it once" in str(refused.value)

    def test_evidence_for_a_run_in_no_list_is_refused(self):
        evidence = [{"run": "999/1", "evidence": "PR #1 merged"}]

        with pytest.raises(IncompleteRecordedChoicesError, match="999/1"):
            _parsed(choices_document(pull_request_evidence=evidence))

    @pytest.mark.parametrize(
        "named",
        [
            {
                "contract_fixes": [
                    {
                        "commit": FIX_COMMIT,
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
            {"overlaps": [{"run": "999/1", "overlapped_by": []}]},
        ],
        ids=["contract fix", "contract bug", "overlap"],
    )
    def test_any_other_run_in_no_list_is_refused(self, named):
        with pytest.raises(IncompleteRecordedChoicesError, match="999/1"):
            _parsed(choices_document(**named))

    def test_a_run_in_the_set_with_no_ancestry_is_refused(self):
        ancestry = choices_document()["ancestry"][:1]

        with pytest.raises(
            IncompleteRecordedChoicesError, match=PULL_REQUEST_RUN
        ):
            _parsed(choices_document(ancestry=ancestry))

    def test_ancestry_naming_an_unknown_marker_is_refused(self):
        ancestry = choices_document()["ancestry"]
        ancestry[1]["contains"] = [{"marker": "PP-9999", "contained": True}]

        with pytest.raises(IncompleteRecordedChoicesError) as refused:
            _parsed(choices_document(ancestry=ancestry))

        assert PULL_REQUEST_RUN in str(refused.value)
        assert "PP-9999" in str(refused.value)

    def test_the_refusal_says_what_to_record(self):
        ancestry = choices_document()["ancestry"][:1]

        with pytest.raises(IncompleteRecordedChoicesError) as refused:
            _parsed(choices_document(ancestry=ancestry))

        assert "; record" in str(refused.value)
