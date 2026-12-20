import pytest

from tasks.shared.ci_log_contract import LIBTEST_PASS_LINE, LOGICAL_CPUS_LINE


def test_a_logical_cpus_line_reads_its_count():
    line = (
        "2026-12-20T17:41:32.1234567Z [host:cpu-counts] "
        "logical CPUs (psutil): 4"
    )

    match = LOGICAL_CPUS_LINE.search(line)

    assert match is not None
    assert match["count"] == "4"


def test_a_libtest_pass_heading_reads_its_feature_set():
    line = (
        "2026-12-20T17:41:32.1234567Z [test:unit:visualiser] "
        "libtest pass: embed-dist"
    )

    match = LIBTEST_PASS_LINE.search(line)

    assert match is not None
    assert match["feature_set"] == "embed-dist"


@pytest.mark.parametrize(
    "line",
    [
        "physical cores (psutil): 4",
        "logical CPUs (psutil): unknown",
        "logical CPUs: 4",
        "usable CPUs (os.process_cpu_count): 4",
    ],
)
def test_a_line_that_is_not_a_logical_cpu_count_is_not_read_as_one(line):
    assert LOGICAL_CPUS_LINE.search(line) is None


@pytest.mark.parametrize(
    "line",
    [
        "libtest pass:",
        "libtest pass: ",
        "libtest passes: embed-dist",
        "running libtest: embed-dist",
    ],
)
def test_a_line_that_is_not_a_pass_heading_is_not_read_as_one(line):
    assert LIBTEST_PASS_LINE.search(line) is None
