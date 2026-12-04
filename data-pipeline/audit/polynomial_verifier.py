"""Verification for a quadratic determined by three rational point values."""
import re
from fractions import Fraction

RATIONAL = re.compile(r"-?[0-9]{1,12}(?:/[1-9][0-9]{0,11})?", re.ASCII)


def rational(value: str) -> Fraction:
    if not isinstance(value, str) or RATIONAL.fullmatch(value) is None:
        raise ValueError("Expected a bounded integer or rational literal")
    return Fraction(value)


def verify_quadratic(points, coefficients) -> bool:
    """Check the unique degree-two candidate exactly, in (a, b, c) order."""
    if len(points) != 3 or len(coefficients) != 3:
        return False
    observations = [(rational(x), rational(y)) for x, y in points]
    if len({x for x, _ in observations}) != 3:
        return False
    a, b, c = map(rational, coefficients)
    return a != 0 and all((a * x + b) * x + c == y for x, y in observations)
