"""Verify a translation from a pinned coordinate statement and the submitted working."""
import re

from grading_algebra import coefficients
from grading_clauses import split_outside_groups
from grading_named_results import numeric_tuple, tuple_components
from grading_writing import normalize

_POINT = r"\(\s*(-?[0-9]{1,8})\s*[,;]\s*(-?[0-9]{1,8})\s*\)"
_STATEMENT = re.compile(
    rf"la translation qui envoie a={_POINT} sur b={_POINT} envoie c={_POINT} sur d\. trouver d et justifier"
)
_GUIDANCE = ("B moins A", "Une translation impose CD=AB.", "C+(B−A)")


def translation_rubric(context, criteria, rules):
    statement = (context or {}).get("statement_latex")
    if not isinstance(statement, str) or len(statement) > 500:
        return False
    match = _STATEMENT.fullmatch(normalize(statement))
    if not match:
        return False
    ax, ay, bx, by, cx, cy = map(int, match.groups())
    dx, dy = bx - ax, by - ay
    expected = {
        1: {"operation": "rational_tuple", "expected": [str(dx), str(dy)]},
        2: None,
        3: {"operation": "rational_tuple", "expected": [str(cx + dx), str(cy + dy)]},
    }
    if (rules != expected or len(criteria) != len(_GUIDANCE)
            or any(criterion.get("step_number") != number or criterion.get("allocated_points") != 1
                   or criterion.get("scoring_guidance") != guidance
                   for number, (criterion, guidance) in enumerate(zip(criteria, _GUIDANCE), 1))):
        return None
    return [str(cx), str(cy)]


def translation_formula(raw):
    horizontal, vertical = tuple_components(raw)
    if "y" in horizontal or "x" in vertical:
        raise ValueError("unexpected coordinate variable")
    x_terms = coefficients(horizontal.strip())
    y_terms = coefficients(vertical.strip().replace("y", "x"))
    if x_terms[1:] != [1] or y_terms[1:] != [1]:
        raise ValueError("the formula does not describe a translation")
    return [str(x_terms[0]), str(y_terms[0])]


def translation_claims(working, source_point):
    """Accept only complete, recognized clauses, with no ignored material."""
    if len(working) > 1000:
        return []
    sentence = normalize(working)
    claims = split_outside_groups(sentence, ";", 10) or [sentence]
    parsed = []
    for group in claims:
        for clause in group.split(". "):
            clause = re.sub(r"^(?:donc|ainsi)\s+", "", clause)
            relation = re.fullmatch(r"(?:(?:la )?translation impose\s+)?(?:cd\s*=\s*ab|ab\s*=\s*cd)", clause)
            if relation:
                parsed.append((2, "cd=ab"))
                continue
            coordinate = re.fullmatch(r"(ab|d)\s*=\s*(.+)", clause)
            try:
                if coordinate:
                    value = numeric_tuple(coordinate[2], degrees=False)
                    parsed.append((1 if coordinate[1] == "ab" else 3, value))
                    continue
                formula = re.fullmatch(r"(?:(?:la )?translation )?t\(x\s*,\s*y\)\s*=\s*(.+?)(?: envoie a sur b)?", clause)
                if formula:
                    parsed.append((1, translation_formula(formula[1])))
                    continue
                displacement = re.fullmatch(r"(?:son |le )?deplacement (?:constant )?est (.+?),? egal a cd", clause)
                if displacement:
                    parsed.append((1, numeric_tuple(displacement[1], degrees=False)))
                    parsed.append((2, "cd=ab"))
                    continue
                image = re.fullmatch(r"t(\(.+?\))\s*=\s*(.+)", clause)
                if image and numeric_tuple(image[1], degrees=False) == source_point:
                    parsed.append((3, numeric_tuple(image[2], degrees=False)))
                    continue
            except (ValueError, TypeError, ZeroDivisionError):
                return []
            return []
    return parsed


def verified_translation(entries, established):
    return 1 in established and bool(entries) and all(value == "cd=ab" for _, value in entries)
