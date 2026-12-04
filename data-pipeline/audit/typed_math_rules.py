"""Closed, exact rule vocabulary for the first curated symbolic criteria."""
from fractions import Fraction
from math import gcd, lcm

from polynomial_verifier import rational

MAX_COEFFICIENTS = 16


def polynomial(values):
    if not isinstance(values, (tuple, list)) or not 1 <= len(values) <= MAX_COEFFICIENTS:
        raise ValueError("Expected a bounded coefficient list")
    terms = [rational(value) for value in values]
    while len(terms) > 1 and terms[-1] == 0:
        terms.pop()
    return terms


def evaluate(coefficients, point):
    value = Fraction(0)
    for coefficient in reversed(coefficients):
        value = value * point + coefficient
    return value


def multiply(left, right):
    result = [Fraction(0)] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            result[i+j] += a*b
    return result


def rational_values(values, *, allow_empty=False):
    if not isinstance(values, (list, tuple)) or len(values) > 32 or (not values and not allow_empty):
        raise ValueError("Expected a bounded list of rational literals")
    return tuple(rational(value) for value in values)


def interval(value):
    if not isinstance(value, dict) or set(value) != {"lower", "upper", "left_closed", "right_closed"}:
        raise ValueError("Invalid interval representation")
    lower, upper = value["lower"], value["upper"]
    left, right = value["left_closed"], value["right_closed"]
    if type(left) is not bool or type(right) is not bool:
        raise ValueError("Interval boundaries require boolean inclusion")
    lower = rational(lower) if lower is not None else None
    upper = rational(upper) if upper is not None else None
    if (lower is None and left) or (upper is None and right):
        raise ValueError("An infinite endpoint cannot be included")
    if lower is not None and upper is not None and (lower > upper or
                                                   (lower == upper and not (left and right))):
        raise ValueError("Invalid interval bounds")
    return lower, upper, left, right


def interval_union(value):
    if not isinstance(value, (list, tuple)) or len(value) > 16:
        raise ValueError("Expected a bounded interval union")
    parts = sorted((interval(part) for part in value),
                   key=lambda part: (part[0] is not None, part[0] or Fraction(0), not part[2]))
    merged = []
    for lower, upper, left, right in parts:
        if not merged:
            merged.append((lower, upper, left, right))
            continue
        prev_lower, prev_upper, prev_left, prev_right = merged[-1]
        connected = (prev_upper is None or lower is None or lower < prev_upper
                     or (lower == prev_upper and (left or prev_right)))
        if not connected:
            merged.append((lower, upper, left, right))
        elif prev_upper is not None:
            if upper is None or upper > prev_upper:
                merged[-1] = (prev_lower, upper, prev_left, right)
            elif upper == prev_upper:
                merged[-1] = (prev_lower, upper, prev_left, right or prev_right)
    return tuple(merged)


def signed_square_root(value):
    if not isinstance(value, dict) or set(value) != {"radicand", "sign"}:
        raise ValueError("Expected the nonnegative square of the value and its sign")
    radicand = rational(value["radicand"])
    sign = value["sign"]
    if (radicand < 0 or type(sign) is not int or sign not in {-1, 0, 1}
            or (radicand == 0) != (sign == 0)):
        raise ValueError("Inconsistent radical and sign")
    return radicand, sign


def positive_integer(value):
    parsed = rational(value)
    if parsed.denominator != 1 or parsed <= 0:
        raise ValueError("Expected a positive integer")
    return parsed.numerator


def arithmetic_expected(rule):
    kind = rule["operation"]
    if kind == "euclidean_division":
        n = positive_integer(rule["dividend"])
        d = positive_integer(rule["divisor"])
        return divmod(n, d)
    if kind in {"gcd", "lcm"}:
        a, b = (positive_integer(value) for value in rule["operands"])
        return (gcd if kind == "gcd" else lcm)(a, b)
    if kind == "weighted_mean":
        values = rational_values(rule["values"])
        weights = [positive_integer(value) for value in rule["weights"]]
        if len(values) != len(weights):
            raise ValueError("Values and weights must align")
        return sum(value * weight for value, weight in zip(values, weights, strict=True)) / sum(weights)
    raise ValueError("Unsupported arithmetic rule")


def verify_rule(rule, response):
    """Return PASS, FAIL or INCONCLUSIVE. Unknown data cannot promote content."""
    try:
        kind = rule["operation"]
        if kind == "euclidean_division":
            passed = rational_values(response) == arithmetic_expected(rule)
        elif kind in {"gcd", "lcm", "weighted_mean"}:
            passed = rational(response) == arithmetic_expected(rule)
        elif kind == "rational":
            passed = rational(response) == rational(rule["expected"])
        elif kind == "rational_tuple":
            passed = rational_values(response) == rational_values(rule["expected"])
        elif kind == "rational_set":
            passed = set(rational_values(response, allow_empty=True)) == set(
                rational_values(rule["expected"], allow_empty=True))
        elif kind == "interval":
            passed = interval(response) == interval(rule["expected"])
        elif kind == "interval_union":
            passed = interval_union(response) == interval_union(rule["expected"])
        elif kind == "signed_square_root":
            passed = signed_square_root(response) == signed_square_root(rule["expected"])
        elif kind == "polynomial":
            passed = polynomial(response) == polynomial(rule["coefficients"])
        elif kind == "polynomial_value":
            computed = evaluate(polynomial(rule["coefficients"]), rational(rule["at"]))
            passed = computed == rational(response)
        elif kind == "polynomial_product":
            computed = multiply(polynomial(rule["left"]), polynomial(rule["right"]))
            passed = polynomial(response) == computed
        else:
            return "INCONCLUSIVE"
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return "INCONCLUSIVE"
    return "PASS" if passed else "FAIL"
