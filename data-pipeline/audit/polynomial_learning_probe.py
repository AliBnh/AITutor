"""Deterministic Chapter 7 grading proof for the source-checked quadratic.

This narrow proof accepts explicit evidence symbols and rational literals. It is
not a general text grader. The storage and HTTP probes cover publication separately.
"""
from fractions import Fraction
import re

from polynomial_verifier import rational

HINTS = (
    "Écris le polynôme sous la forme ax²+bx+c.",
    "Utilise d'abord P(0) pour déterminer c, puis écris deux équations en a et b.",
    "De P(1)=5 tu obtiens b=−a. Remplace b dans l'équation obtenue avec P(−2)=3.",
)
LABELS = (
    (re.compile(r"c\s*=\s*(.+)"), "constant", Fraction(5)),
    (re.compile(r"a\s*\+\s*b\s*=\s*(.+)"), "first_equation", Fraction(0)),
    (re.compile(r"4a\s*-\s*2b\s*=\s*(.+)"), "second_equation", Fraction(-2)),
    (re.compile(r"a\s*=\s*(.+)"), "quadratic", Fraction(-1, 3)),
    (re.compile(r"b\s*=\s*(.+)"), "linear", Fraction(1, 3)),
    (re.compile(r"t\s*=\s*(.+)"), "factored_coefficient", Fraction(-1, 3)),
)


def grade_ordered_work(lines):
    known = {}
    unresolved = []
    for index, raw in enumerate(lines, 1):
        line = raw.strip().replace("−", "-")
        if not line:
            continue
        if line == "P=5+t*x*(x-1)":
            known["factored_form"] = (True, index)
            continue
        if line == "P(-2)=5+6t=3":
            known["factored_equation"] = (True, index)
            continue
        for pattern, label, expected in LABELS:
            match = pattern.fullmatch(line)
            if match:
                try:
                    known[label] = (rational(match[1].strip()) == expected, index)
                except ValueError:
                    unresolved.append(index)
                break
        else:
            unresolved.append(index)

    def criterion(labels):
        return {"points": int(all(known.get(key, (False, 0))[0] for key in labels)),
                "lines": [known[key][1] for key in labels if key in known]}

    # Both valid methods can satisfy each of the same three criteria.
    ordinary = [criterion(("constant",)),
                criterion(("first_equation", "second_equation")),
                criterion(("quadratic", "linear"))]
    factored = [criterion(("factored_form",)),
                criterion(("factored_equation",)),
                criterion(("factored_coefficient",))]
    ordinary[-1]["points"] *= 2
    factored[-1]["points"] *= 2
    candidates = [ordinary, factored]
    total = lambda criteria: sum(item["points"] for item in criteria)
    chosen = max(candidates, key=total)
    provisional = bool(unresolved) or not known
    return {
        "status": "PROVISIONAL" if provisional else "FINAL",
        "criteria": chosen,
        "total": None if provisional else total(chosen),
        "maximum": 4,
        "unresolved_lines": unresolved,
    }


class PolynomialAttempt:
    """Application proof state for one accepted submission and its revisions."""

    def __init__(self, mastery=Fraction(0)):
        self.mastery = mastery
        self.attempts = 0
        self.hints_used = 0
        self.final = None
        self.surrendered = False

    def next_hint(self):
        if self.surrendered or self.final is not None or self.hints_used == len(HINTS):
            return None
        hint = HINTS[self.hints_used]
        self.hints_used += 1
        return hint

    def surrender(self):
        if self.final is None:
            self.surrendered = True

    def submit(self, lines):
        if self.surrendered:
            raise ValueError("Surrendered attempts do not receive grades")
        if self.final is not None:
            return self.final
        if not any(line.strip() for line in lines):
            raise ValueError("Working is required")
        self.attempts = 1
        result = grade_ordered_work(lines)
        if result["status"] == "FINAL":
            ratio = Fraction(result["total"], result["maximum"])
            self.mastery = Fraction(7, 10)*self.mastery + Fraction(3, 10)*ratio
            self.final = result
        return result
