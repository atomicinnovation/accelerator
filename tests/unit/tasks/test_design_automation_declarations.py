import re

import pytest
from invoke import Context, Exit

from tasks.shared.paths import REPO_ROOT
from tasks.test import integration
from tasks.test.design_automation import (
    PLAYWRIGHT_DIR,
    refuse_unsupervised_runtime_suite,
)

_SUPERVISED_SUITE = """
import { daemonTestsAgainst } from './daemon-test-declaration.js';

const daemonTest = daemonTestsAgainst({ token, startUpMs: 6000 });

daemonTest('asserts', { timeout: 2000 }, async daemons => {
  await daemons.startDaemon();
});
"""


@pytest.mark.parametrize(
    "node_test_import",
    [
        "import { test } from 'node:test';",
        'import { it } from "node:test";',
        "import test from 'node:test';",
        "import {\n  describe,\n  test as nodeTest,\n} from 'node:test';",
        "const { test } = await import('node:test');",
        "const { test } = require('node:test');",
        "const { test } = await import(`node:test`);",
        "const url = 'http://h/'; const { test } = require('node:test');",
        "const glob = '/*'; const { test } = require('node:test');",
    ],
)
def test_a_runtime_suite_that_reaches_node_test_itself_is_refused(
    node_test_import,
):
    with pytest.raises(Exit, match=r"suite\.test\.js .*node:test"):
        refuse_unsupervised_runtime_suite(
            "suite.test.js", f"{node_test_import}\n{_SUPERVISED_SUITE}"
        )


def test_a_runtime_suite_that_sets_its_own_cold_start_bound_is_refused():
    source = _SUPERVISED_SUITE.replace(
        "startUpMs: 6000", "startUpMs: 6000, coldStartBoundMs: 0"
    )

    with pytest.raises(Exit, match=r"suite\.test\.js .*coldStartBoundMs"):
        refuse_unsupervised_runtime_suite("suite.test.js", source)


@pytest.mark.parametrize(
    "comment",
    [
        "// a test ('x') from 'node:test' would escape coldStartBoundMs",
        "/*\n * test ('x') from 'node:test'\n * coldStartBoundMs\n */",
        "const url = 'http://h/'; // unlike 'node:test'",
    ],
)
def test_a_supervised_runtime_suite_is_accepted_whatever_its_comments_say(
    comment,
):
    refuse_unsupervised_runtime_suite(
        "suite.test.js", f"{comment}\n{_SUPERVISED_SUITE}"
    )


@pytest.mark.parametrize("name", integration._DESIGN_AUTOMATION_RUNTIME_SUITES)
def test_the_lanes_runtime_suites_are_accepted(name):
    source = (REPO_ROOT / PLAYWRIGHT_DIR / name).read_text()

    refuse_unsupervised_runtime_suite(name, source)


@pytest.mark.parametrize(
    "unsupervised", integration._DESIGN_AUTOMATION_RUNTIME_SUITES
)
def test_the_runtime_lane_refuses_an_unsupervised_suite_before_running_any(
    mocker, monkeypatch, tmp_path, unsupervised
):
    monkeypatch.setenv("ACCELERATOR_TREE_DRIVER", str(tmp_path))
    monkeypatch.setenv("ACCELERATOR_TREE_BROWSER", str(tmp_path))
    monkeypatch.setattr(integration, "repo_root", lambda: tmp_path)
    root = tmp_path / PLAYWRIGHT_DIR
    root.mkdir(parents=True)
    for name in integration._DESIGN_AUTOMATION_RUNTIME_SUITES:
        (root / name).write_text(_SUPERVISED_SUITE)
    (root / unsupervised).write_text(
        f"import {{ test }} from 'node:test';\n{_SUPERVISED_SUITE}"
    )
    context = mocker.MagicMock(spec=Context)

    with pytest.raises(Exit, match=rf"{unsupervised} .*node:test"):
        integration.design_automation(context)

    context.run.assert_not_called()


def _runtime_lane_documentation() -> str:
    readme = (REPO_ROOT / "tasks/README.md").read_text()
    _, _, onwards = readme.partition("### The design-automation runtime lane\n")
    section, _, _ = onwards.partition("\n### ")
    return section


def test_the_documented_cold_start_bound_is_the_one_daemon_tests_get():
    declaration = (
        REPO_ROOT / PLAYWRIGHT_DIR / "daemon-test-declaration.js"
    ).read_text()
    bound = re.search(r"COLD_START_BOUND_MS = (\d+);", declaration)
    documented = re.search(
        r"`COLD_START_BOUND_MS`,\s+(\d+)\s+s\b", _runtime_lane_documentation()
    )

    assert bound, "daemon-test-declaration.js states no bound"
    assert documented, "tasks/README.md states no bound in seconds"
    assert int(documented[1]) * 1000 == int(bound[1])
