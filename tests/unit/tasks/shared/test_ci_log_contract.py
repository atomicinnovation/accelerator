from tasks.shared.ci_log_contract import LOGICAL_CPUS_LINE


def test_a_logical_cpus_line_reads_its_count():
    line = (
        "2026-12-20T17:41:32.1234567Z [host:cpu-counts] "
        "logical CPUs (psutil): 4"
    )

    match = LOGICAL_CPUS_LINE.search(line)

    assert match is not None
    assert match["count"] == "4"
