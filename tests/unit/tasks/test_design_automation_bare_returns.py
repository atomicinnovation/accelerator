import pytest
from invoke import Exit

from tasks.test.design_automation import (
    bare_returns_in_tests,
    refuse_unguarded_runtime_suite,
)

_HELPER_RETURN = """
function helper(value) {
  if (!value) return;
  return value;
}
"""


@pytest.mark.parametrize("opener", ["test", "daemonTest"])
def test_a_bare_return_inside_a_test_body_is_reported(opener):
    source = (
        f"{opener}('gated', {{ timeout: 2000 }}, async daemons => {{\n"
        "  if (!installed) return;\n"
        "});\n"
    )

    assert bare_returns_in_tests(source) == ["line 2: if (!installed) return;"]


def test_a_helpers_return_outside_any_test_body_is_not_reported():
    source = (
        _HELPER_RETURN
        + "daemonTest('uses it', { timeout: 2000 }, async daemons => {\n"
        "  helper(1);\n"
        "});\n"
    )

    assert bare_returns_in_tests(source) == []


def test_a_runtime_suite_with_no_recognised_test_body_is_refused():
    source = (
        _HELPER_RETURN
        + "renamedTest('hidden', { timeout: 2000 }, async daemons => {\n"
        "  if (!installed) return;\n"
        "});\n"
    )

    with pytest.raises(Exit, match="no test body"):
        refuse_unguarded_runtime_suite("suite.test.js", source)


def test_a_runtime_suite_returning_early_inside_a_test_body_is_refused():
    source = (
        "daemonTest('gated', { timeout: 2000 }, async daemons => {\n"
        "  if (!installed) return;\n"
        "});\n"
    )

    with pytest.raises(Exit, match="returns early inside a test body"):
        refuse_unguarded_runtime_suite("suite.test.js", source)


def test_a_runtime_suite_whose_test_bodies_return_nothing_early_is_accepted():
    source = (
        "daemonTest('asserts', { timeout: 2000 }, async daemons => {\n"
        "  await daemons.startDaemon();\n"
        "});\n"
    )

    refuse_unguarded_runtime_suite("suite.test.js", source)
