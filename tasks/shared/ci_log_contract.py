import re

LOGICAL_CPUS = "logical CPUs (psutil)"
LOGICAL_CPUS_LINE = re.compile(rf"{re.escape(LOGICAL_CPUS)}: (?P<count>\d+)")
