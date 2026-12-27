from datetime import UTC, datetime

import pytest

from tasks.build import assert_launcher_carries_build_stamp
from tasks.shared.launcher_build_stamp import BuildWindow, LauncherVersionReport
from tests.support.artefacts import claim_task_built


def test_a_dev_built_launcher_reports_an_unknown_build_time():
    launcher = claim_task_built("accelerator")

    assert LauncherVersionReport.read(launcher).built == "unknown"


def test_a_dev_built_launcher_is_refused_for_its_unknown_build_time():
    launcher = claim_task_built("accelerator")
    now = datetime.now(tz=UTC)

    with pytest.raises(RuntimeError, match=r"'unknown'.*release-profile"):
        assert_launcher_carries_build_stamp(
            launcher, BuildWindow.since_commit(now, now)
        )
