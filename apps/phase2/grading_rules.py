"""Apply the curated exact rule vocabulary to explicitly attributed evidence."""
from collections import defaultdict
from decimal import Decimal
import json
import re

import pipeline  # noqa: F401
from typed_math_rules import verify_rule
from grading_algebra import coefficients, exact_rational, verified_chain
from grading_clauses import split_outside_groups
from grading_proofs import bound_proof, proof_evidence, unlabelled_proof
from grading_writing import extract, resolve_spec, verified_proof
from grading_named_results import attribute, named_rubric
from grading_notation import division_evidence, structured_evidence
from grading_euclid import euclidean_calculation, euclidean_rubric
from grading_translation import translation_claims, translation_rubric, verified_translation

EVIDENCE = re.compile(r"crit[eè]re\s+([1-9][0-9]?)\s*:\s*(.+)", re.IGNORECASE)
FRACTION = re.compile(r"(-?)\\(?:d?frac)\{(-?[0-9]+)\}\{([0-9]+)\}")


def candidate(raw):
    value = raw.strip().removeprefix("$").removesuffix("$").strip().replace("−", "-")
    fraction = FRACTION.fullmatch(value)
    if fraction:
        sign, numerator, denominator = fraction.groups()
        return f"{int(sign + '1') * int(numerator)}/{denominator}"
    if value.startswith(("[", "{")):
        try:
            parsed = json.loads(value, parse_float=str, parse_int=str)
            if isinstance(parsed, dict) and parsed.get("sign") in ("-1", "0", "1"):
                parsed["sign"] = int(parsed["sign"])
            return parsed
        except ValueError:
            return value
    return value


def symbolic_rational(rule, value):
    try:
        return ("PASS" if verified_chain(value, exact_rational) == exact_rational(rule["expected"]) else "FAIL")
    except (TypeError, ValueError, KeyError, ZeroDivisionError):
        return "INCONCLUSIVE"


def verify_evidence(rule, value):
    if rule.get("operation") == "euclidean_division" and isinstance(value, str):
        try:
            value = division_evidence(rule, value)
        except (KeyError, TypeError, ValueError):
            return "INCONCLUSIVE"
    elif rule.get("operation") in {"polynomial", "polynomial_product"} and isinstance(value, str):
        try:
            value = [str(term) for term in verified_chain(value, coefficients)]
        except (ValueError, ZeroDivisionError):
            return "INCONCLUSIVE"
    elif rule.get("operation") in {"interval", "interval_union", "rational_tuple", "rational_set"} and isinstance(value, str):
        try:
            value = structured_evidence(rule["operation"], value)
        except (ValueError, ZeroDivisionError):
            return "INCONCLUSIVE"
    return verify_rule(rule, value)


def criterion_rule(criterion):
    try:
        rule = json.loads(criterion.get("sympy_validation_rule") or "null")
    except (ValueError, TypeError):
        return None
    return rule if isinstance(rule, dict) else None


def division_claim(rules, working):
    divisions = [(number, rule) for number, rule in rules.items()
                 if rule and rule.get("operation") == "euclidean_division"]
    if len(divisions) != 1:
        return None
    number, rule = divisions[0]
    try:
        return number, division_evidence(rule, working)
    except (KeyError, TypeError, ValueError):
        return None


def named_claims(named, working):
    if not named:
        return []
    clauses = split_outside_groups(working, ";", 12)
    if clauses:
        claims = [attribute(named, clause) for clause in clauses]
        return claims if all(claim is not None for claim in claims) else []
    claim = attribute(named, working)
    return [claim] if claim else []


def grade(criteria, steps, context=None):
    evidence = defaultdict(list)
    rules = {criterion["step_number"]: criterion_rule(criterion) for criterion in criteria}
    writing_spec = resolve_spec(context, criteria)
    proof_spec = bound_proof(context, criteria)
    euclidean = euclidean_rubric(context, criteria, rules)
    translation = translation_rubric(context, criteria, rules)
    named = named_rubric(context, criteria)
    inferred = []
    unsupported_writing = False
    for line in steps:
        working = line["working_latex"].strip()
        match = EVIDENCE.fullmatch(working)
        if match:
            evidence[int(match[1])].append((line["line_number"], candidate(match[2])))
        else:
            attributed = extract(writing_spec, working) or unlabelled_proof(proof_spec, working)
            if attributed:
                number, value = attributed
                inferred.append((number, line["line_number"], candidate(value)))
            else:
                division = division_claim(rules, working)
                claims = [division] if division else named_claims(named, working)
                if translation and not claims:
                    claims = translation_claims(working, translation)
                if euclidean and not claims:
                    claims = euclidean_calculation(working, euclidean)
                if claims:
                    inferred.extend((number, line["line_number"], value) for number, value in claims)
                elif working:
                    unsupported_writing = True
    if not unsupported_writing:
        for number, line_number, value in inferred:
            evidence[number].append((line_number, value))
    results = []
    established = {}
    for criterion in criteria:
        entries = evidence[criterion["step_number"]]
        rule = rules[criterion["step_number"]]
        sympy = rule is not None and rule.get("operation") == "rational"
        verifier = symbolic_rational if sympy else verify_evidence
        verdicts = {verifier(rule, value) for _, value in entries} if rule else set()
        if verdicts == {"PASS"}:
            outcome, explanation = "EQUIVALENT", "Le résultat indiqué est équivalent au résultat attendu."
        elif rule is None and (proof_evidence(proof_spec, criterion["step_number"], entries, established)
                               or verified_proof(writing_spec, criterion["step_number"], entries)
                               or (translation and criterion["step_number"] == 2
                                   and verified_translation(entries, established))):
            outcome, explanation = "EQUIVALENT", "Les hypothèses et l’étape de démonstration ont été vérifiées."
        elif verdicts == {"FAIL"}:
            outcome, explanation = "NOT_EQUIVALENT", "Le résultat indiqué diffère du résultat attendu. Vérifiez le calcul."
        else:
            outcome = "INCONCLUSIVE"
            explanation = ("Précisez le résultat associé à ce critère et indiquez votre raisonnement."
                           if rule else "Ce critère demande une vérification du raisonnement.")
            label = next((alias for alias, (number, _) in named.items()
                          if number == criterion["step_number"]), None)
            if label:
                explanation += f" Vous pouvez écrire « {label} = … » sur une ligne."
        if outcome == "EQUIVALENT":
            established[criterion["step_number"]] = max(line for line, _ in entries)
        results.append({**criterion, "score": criterion["allocated_points"] if outcome == "EQUIVALENT" else Decimal(0),
                        "outcome": outcome, "explanation": explanation, "category": None,
                        "lines": list(dict.fromkeys(line for line, _ in entries)),
                        "sympy_verified": sympy and outcome in ("EQUIVALENT", "NOT_EQUIVALENT")})
    return results
