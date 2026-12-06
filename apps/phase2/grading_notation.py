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
