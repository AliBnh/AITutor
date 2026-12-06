"""Interpret exact French interval and set notation without evaluating arbitrary input."""
import re

from grading_algebra import exact_rational


def rational_token(value):
    return str(exact_rational(value.strip()))


def interval_literal(value):
    match = re.fullmatch(r"([\[\](])\s*([^;]{1,120})\s*;\s*([^;]{1,120})\s*([\[\])])", value)
    if not match:
        raise ValueError("expected interval notation")
    left, lower, upper, right = match.groups()
    lower, upper = lower.strip(), upper.strip()
    return {
        "lower": None if lower in {"-∞", "-inf"} else rational_token(lower),
        "upper": None if upper in {"∞", "+∞", "inf", "+inf"} else rational_token(upper),
        "left_closed": left == "[",
        "right_closed": right == "]",
    }


def division_evidence(rule, value):
    """Read an explicit quotient, remainder and justification from one criterion."""
    if len(value) > 1000:
        raise ValueError("division evidence too long")
    value = value.replace("≤", "<=").replace(r"\leq", "<=").replace("−", "-")
    match = re.fullmatch(
        r"q\s*=\s*(-?\d{1,12})\s*[,;]\s*r\s*=\s*(-?\d{1,12})"
        r"\s*;\s*0\s*<=\s*(r|-?\d{1,12})\s*<\s*(\d{1,12})",
        value, re.IGNORECASE | re.ASCII,
    )
    if not match:
        raise ValueError("expected quotient, remainder and bounds")
    quotient, remainder, middle, upper = match.groups()
    if int(upper) != int(rule["divisor"]) or (middle.lower() != "r" and int(middle) != int(remainder)):
        raise ValueError("bounds refer to a different division")
    return [quotient, remainder]


def structured_evidence(operation, value):
    if not isinstance(value, str) or len(value) > 1000:
        return value
    value = value.replace(r"\left", "").replace(r"\right", "").replace(r"\infty", "∞")
    value = value.replace(r"\cup", "∪").replace("−", "-").strip()
    if operation == "interval":
        return interval_literal(value)
    if operation == "interval_union":
        if value in {r"\emptyset", "∅"}:
            return []
        terms = value.split("∪")
        if len(terms) > 16:
            raise ValueError("too many intervals")
        return [interval_literal(term.strip()) for term in terms]
    if operation == "rational_set":
        value = value.replace(r"\{", "{").replace(r"\}", "}")
        if value in {r"\emptyset", "∅", "{}"}:
            return []
    bounds = {"rational_tuple": ("(", ")"), "rational_set": ("{", "}")}
    start, end = bounds[operation]
    if not (value.startswith(start) and value.endswith(end)):
        raise ValueError("expected delimited rational values")
    terms = value[1:-1].split(";")
    if not 1 <= len(terms) <= 32:
        raise ValueError("too many values")
    return [rational_token(term) for term in terms]
