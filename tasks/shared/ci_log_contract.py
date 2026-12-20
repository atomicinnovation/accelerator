import re

LOGICAL_CPUS = "logical CPUs (psutil)"
LOGICAL_CPUS_LINE = re.compile(rf"{re.escape(LOGICAL_CPUS)}: (?P<count>\d+)")

LIBTEST_PASS = "libtest pass"  # noqa: S105 — a log label, not a credential
LIBTEST_PASS_LINE = re.compile(
    rf"{re.escape(LIBTEST_PASS)}: (?P<feature_set>\S+)"
)
