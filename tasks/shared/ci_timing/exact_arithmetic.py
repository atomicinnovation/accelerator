from collections.abc import Sequence
from fractions import Fraction


def exactly(value: object) -> Fraction:
    return Fraction(str(value))


def median(values: Sequence[Fraction]) -> Fraction:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2
