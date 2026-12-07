"""Verify the individual calculations in a written Euclidean division."""
import re

from grading_clauses import split_outside_groups
from grading_writing import normalize

_STATEMENT = re.compile(r"diviser ([0-9]{1,8}) par ([1-9][0-9]{0,7})\. donner quotient et reste et expliquer pourquoi ce reste convient")
_N = r"([0-9]{1,12})"
_PRODUCT = re.compile(rf"{_N}\s*[×*]\s*{_N}\s*=\s*{_N}")
_DIFFERENCE = re.compile(rf"{_N}\s*-\s*{_N}\s*=\s*{_N}")
_BOUNDS = re.compile(rf"0\s*(?:≤|<=)\s*{_N}\s*<\s*{_N}")
_ANSWER = re.compile(rf"q\s*=\s*{_N}\s*(?:et|,)\s*r\s*=\s*{_N}")


def euclidean_rubric(context, criteria, rules):
    statement = (context or {}).get("statement_latex")
    match = _STATEMENT.fullmatch(normalize(statement)) if isinstance(statement, str) and len(statement) < 500 else None
    if not match:
        return None
    dividend, divisor = map(int, match.groups())
    quotient, remainder = divmod(dividend, divisor)
    expected = {
        1: {"operation": "rational", "expected": str(divisor * quotient)},
        2: {"operation": "rational", "expected": str(remainder)},
        3: {"operation": "euclidean_division", "dividend": str(dividend), "divisor": str(divisor)},
    }
    guidance = (f"Calculer le produit {divisor}×{quotient}.", f"Soustraire ce produit de {dividend}.",
                f"Donner quotient puis reste et vérifier 0≤r<{divisor}.")
    if (rules != expected or len(criteria) != len(guidance)
            or any(row.get("step_number") != number or row.get("allocated_points") != 1
                   or row.get("scoring_guidance") != text
                   for number, (row, text) in enumerate(zip(criteria, guidance), 1))):
        return None
    return dividend, divisor, quotient


def euclidean_calculation(working, parameters):
    if len(working) > 1000:
        return []
    dividend, divisor, quotient = parameters
    sentence = normalize(working)
    chunks = split_outside_groups(sentence, ";", 8) or [sentence]
    claims = []
    bounds = None
    answer = None
    for chunk in chunks:
        if match := _PRODUCT.fullmatch(chunk):
            left, right, result = map(int, match.groups())
            if sorted((left, right)) != sorted((divisor, quotient)) or left * right != result:
                return []
            claims.append((1, str(result)))
        elif match := _DIFFERENCE.fullmatch(chunk):
            left, right, result = map(int, match.groups())
            if left != dividend or right != divisor * quotient or left - right != result:
                return []
            claims.append((2, str(result)))
        elif match := _BOUNDS.fullmatch(chunk.split(",", 1)[0]):
            if bounds is not None:
                return []
            bounds = tuple(map(int, match.groups()))
            if bounds[1] != divisor or not 0 <= bounds[0] < bounds[1]:
                return []
            if "," in chunk:
                raw_answer = re.sub(r"^donc\s+", "", chunk.split(",", 1)[1].strip())
                if answer is not None or not (match := _ANSWER.fullmatch(raw_answer)):
                    return []
                answer = tuple(map(int, match.groups()))
        elif match := _ANSWER.fullmatch(re.sub(r"^donc\s+", "", chunk)):
            if answer is not None:
                return []
            answer = tuple(map(int, match.groups()))
        else:
            return []
    if answer is not None:
        if bounds != (answer[1], divisor):
            return []
        claims.append((3, list(map(str, answer))))
    return claims
