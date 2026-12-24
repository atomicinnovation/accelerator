from fractions import Fraction
from typing import Final

DURATION_TOLERANCE: Final = Fraction(5, 100)


def within_duration_tolerance(value: Fraction, *, of: Fraction) -> bool:
    return abs(value - of) <= of * DURATION_TOLERANCE
