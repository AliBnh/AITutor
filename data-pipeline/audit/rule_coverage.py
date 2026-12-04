"""Measure machine-readable reference coverage against the whole library rubric."""
from collections import Counter
import json

from sympy import Poly, Rational, Symbol, expand, latex, sqrt
from sympy.parsing.latex import parse_latex
from sympy.polys.polyerrors import PolynomialError
from sympy.parsing.latex.errors import LaTeXParsingError

from compile_curated import BASE, compile_catalog
from typed_math_rules import polynomial, signed_square_root, verify_rule
from polynomial_verifier import rational


def parse_reference(value, kind):
    if kind == "signed_square_root":
        radicand, sign = signed_square_root(value)
        expression = sign * sqrt(Rational(radicand.numerator, radicand.denominator))
        return (parse_latex(latex(expression), strict=True) - expression).equals(0) is True
    if kind in {"rational_tuple", "rational_set", "euclidean_division"}:
        return all(parse_reference(entry, "rational") for entry in value)
    if kind == "interval_union":
        return all(parse_reference(part, "interval") for part in value)
    if kind == "interval":
        return all(endpoint is None or parse_reference(endpoint, "rational")
                   for endpoint in (value["lower"], value["upper"]))
    x = Symbol("x")
    if isinstance(value, list):
        verified = polynomial(value)
        expression = sum(Rational(n.numerator, n.denominator)*x**i
                         for i, n in enumerate(verified))
        return Poly(expand(parse_latex(latex(expression), strict=True).doit()), x) == Poly(expression, x)
    number = rational(value)
    expression = Rational(number.numerator, number.denominator)
    parsed = parse_latex(latex(expression), strict=True)
    return (parsed - expression).equals(0) is True


def rule_coverage():
    rules = json.loads((BASE / "typed_rules.json").read_text(encoding="utf-8-sig"))
    catalog = {item["record_id"]: item for chapter in compile_catalog()
               for item in chapter["exercises"]}
    counts = Counter()
    counts["library_criteria"] = sum(len(item["criteria"]) for item in catalog.values()
                                    if not item["evaluation_only"])
    seen = set()
    failures = []
    for identifier, steps in rules.items():
        exercise = catalog[identifier]
        rubric = {criterion["step_number"] for criterion in exercise["criteria"]}
        for step, spec in steps.items():
            key = (identifier, int(step))
            if key in seen or key[1] not in rubric:
                raise ValueError(f"Rule does not map uniquely to a criterion: {key}")
            seen.add(key)
            if exercise["evaluation_only"]:
                counts["evaluation_components"] += 1
                continue
            counts["library_components_with_rules"] += 1
            try:
                passed = (verify_rule(spec["rule"], spec["reference"]) == "PASS"
                          and parse_reference(spec["reference"], spec["rule"]["operation"]))
            except (TypeError, ValueError, ArithmeticError, PolynomialError, LaTeXParsingError):
                passed = False
            if passed:
                counts["library_components_roundtrip"] += 1
            else:
                failures.append(key)
    return {"counts": dict(counts), "failures": failures,
            "criterion_gate": "UNVERIFIED",
            "scope": "Typed numeric and polynomial components, excluding evaluation-only exercises."}


if __name__ == "__main__":
    report = rule_coverage()
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report["failures"])))


