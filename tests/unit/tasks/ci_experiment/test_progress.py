from datetime import UTC, datetime

from tasks.ci_experiment.progress import PrintedProgress


def test_each_report_is_a_line_stamped_with_utc_time(capsys):
    moment = datetime(2026, 12, 20, 12, 34, 56, tzinfo=UTC)

    PrintedProgress(now=lambda: moment).report("waiting for the push lock")

    assert capsys.readouterr().out == (
        "2026-12-20T12:34:56Z waiting for the push lock\n"
    )
