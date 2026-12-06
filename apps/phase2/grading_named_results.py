"""Resolve reviewed names attached to a pinned curriculum rubric."""
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

from grading_algebra import exact_rational, verified_chain
from grading_writing import normalize

MANIFEST = json.loads(Path(__file__).with_name("grading_named_results.json").read_text(encoding="utf-8"))


def signature(statement, criteria):
    payload = [statement, [
        [criterion["step_number"], str(Decimal(criterion["allocated_points"]).normalize()),
         criterion["scoring_guidance"], json.loads(criterion["sympy_validation_rule"] or "null")]
        for criterion in criteria
    ]]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def named_rubric(context, criteria):
    if (not context or context.get("exercise_version") != 1
            or context.get("rubric_version") != "draft-v0"):
        return {}
    spec = MANIFEST.get(context.get("import_key"))
    if not spec:
        return {}
    try:
        if signature(context.get("statement_latex"), criteria) != spec["signature"]:
            return {}
    except (TypeError, ValueError, KeyError):
        return {}
    names = {}
    for criterion, aliases in zip(criteria, spec["aliases"], strict=True):
        if not aliases:
            continue
        kind = json.loads(criterion["sympy_validation_rule"])["operation"]
        for alias in aliases:
            if alias in names:
                return {}
            names[alias] = (criterion["step_number"], kind)
    return names


def scalar(expression):
    decimal = re.fullmatch(r"(-?)([0-9]{1,10})[,.]([0-9]{1,8})", expression)
    if decimal:
        sign, integer, fraction = decimal.groups()
        expression = f"{sign}{int(integer + fraction)}/{10 ** len(fraction)}"
    return exact_rational(expression)


def number(expression):
    return str(verified_chain(expression, scalar))


def tuple_components(raw):
    if not (raw.startswith("(") and raw.endswith(")")):
        raise ValueError("expected an ordered tuple")
    body = raw[1:-1]
    if ";" in body:
        return body.split(";")
    if body.count(",") <= 1:
        return body.split(",")
    raise ValueError("use a semicolon to separate components containing decimal commas")


def attribute(names, working):
    if not names:
        return None
    sentence = normalize(working)
    match = re.fullmatch(r"(?:(?:donc|ainsi) )?(.+?)\s*(?:=| vaut | est de )\s*(.+)", sentence)
    if not match:
        return None
    label = match[1].replace("π", "pi").replace("²", "2")
    if label not in names:
        return None
    number_index, kind = names[label]
    raw = match[2]
    degrees = label in {"angle par unite", "l'angle par unite", "angles", "les angles",
                        "somme des angles", "la somme des angles"}
    if "°" in raw and not degrees:
        return number_index, None
    try:
        if kind == "rational_tuple":
            values = tuple_components(raw)
            return number_index, [number(value.strip().removesuffix("°").strip()) for value in values]
        return number_index, number(raw.removesuffix("°").strip())
    except (ValueError, TypeError, ZeroDivisionError):
        return number_index, None
