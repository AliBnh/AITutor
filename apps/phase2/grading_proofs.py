"""Exact certificates for selected original BIOF geometry rubrics."""
from decimal import Decimal
import json
import re

from grading_algebra import exact_rational


PLAN_STATEMENT = "A et B sont distincts; C n’est pas sur (AB). Un plan P contient (AB) et C. Un plan Q contient A, B et C. Montrer que P=Q."
MIDPOINT_STATEMENT = "A et B se projettent sur une droite d en A′ et B′ distincts, selon une même direction autorisée. I est le milieu de [AB]. Prouver que son projeté est le milieu de [A′B′]."
MINIMUM_STATEMENT = "Dans un repère orthonormé, M=(2,5) et d est l’axe horizontal. Montrer que la distance de M à un point P quelconque de d est au moins 5, avec égalité pour un seul P."
OPPOSITE_STATEMENT = "A=(−2,3) et B=(4,1). Calculer AB et BA et donner leur relation."
PLAN_RULES = {
    1: ("A et B appartiennent à P puisque (AB) y est incluse, et C appartient à P. Q contient les trois par hypothèse.", ()),
    2: ("C est extérieur à (AB), donc A,B,C ne sont pas alignés.", ()),
    3: ("Trois points non alignés déterminent un unique plan, donc P=Q.", (1, 2)),
}
MIDPOINT_RULES = {
    2: ("La même direction de projection et A′≠B′ permettent d’appliquer Thalès.", ()),
    3: ("A′I′/A′B′=AI/AB et I′ appartient au segment.", (1, 2)),
    4: ("Le point du segment situé à la moitié de sa longueur est son milieu.", (3,)),
}
MINIMUM_RULES = {
    2: ("Pour P≠H, Pythagore donne MP²=MH²+HP² dans le triangle rectangle.", (1,)),
    3: ("Si P≠H alors HP²>0 et donc MP>5.", (2,)),
    4: ("Pour P=H, MP=5 et ce cas est unique.", (3,)),
}
OPPOSITE_RULES = {3: ("Les deux différences s’opposent composante par composante.", (1, 2))}


def tokens(value):
    if not isinstance(value, str):
        return []
    return (re.sub(r"\s+", "", value).casefold().replace("′", "'").replace("∈", "in")
            .replace("≠", "!=").replace("²", "^2").split(";"))


def plane(step, value):
    clauses = tokens(value)
    if step == 1:
        memberships = [re.fullmatch(r"\{([abc]),([abc]),([abc])\}in([pq])", clause) for clause in clauses]
        return (len(memberships) == 2 and all(memberships)
                and all(set(match.groups()[:3]) == {"a", "b", "c"} for match in memberships)
                and {match[4] for match in memberships} == {"p", "q"})
    if step == 2:
        return len(clauses) == 3 and set(clauses) in (
            {"a!=b", "cnotin(ab)", "nonalignes(a,b,c)"}, {"b!=a", "cnotin(ab)", "nonalignes(a,b,c)"})
    return len(clauses) == 2 and set(clauses) in ({"plan_unique(a,b,c)", "p=q"}, {"plan_unique(a,b,c)", "q=p"})


def midpoint(step, value):
    clauses = tokens(value)
    if step == 2:
        return len(clauses) == 3 and set(clauses) in (
            {"meme_direction", "a'!=b'", "thales"}, {"meme_direction", "b'!=a'", "thales"})
    if step == 3:
        if len(clauses) != 2 or "i'in[a'b']" not in clauses:
            return False
        ratio = next(clause for clause in clauses if clause != "i'in[a'b']") if clauses.count("i'in[a'b']") == 1 else ""
        sides = ratio.split("=")
        if sides in [["a'i'/a'b'", "ai/ab"], ["ai/ab", "a'i'/a'b'"]]:
            return True
        if len(sides) == 2 and "a'i'/a'b'" in sides:
            other = sides[1 - sides.index("a'i'/a'b'")]
            try:
                return exact_rational(other) == exact_rational("1/2")
            except (ValueError, ZeroDivisionError):
                return False
        return False
    return len(clauses) == 2 and set(clauses) == {"milieu_par_rapport", "milieu(i',[a'b'])"}


def minimum(step, value):
    clauses = tokens(value)
    if step == 2:
        branches = ({"p!=h", "rectangle(mhp,h)", f"mp^2={term}"} for term in (
            "mh^2+hp^2", "hp^2+mh^2", "25+hp^2", "hp^2+25"))
        return len(clauses) == 3 and any(set(clauses) == branch for branch in branches)
    if step == 3:
        return len(clauses) == 3 and set(clauses) == {"p!=h", "hp^2>0", "mp>5"}
    return len(clauses) == 4 and set(clauses) == {"p=h", "mp=mh", "mh=5", "minimum_unique(h)"}


def opposite(step, value):
    if not isinstance(value, str):
        return False
    sides = re.sub(r"\s+", "", value.casefold().replace("−", "-")).split("=")
    return len(sides) == 2 and set(sides) in ({"ba", "-ab"}, {"ab", "-ba"})


PROOFS = {
    "curated-G14-01": (PLAN_STATEMENT, PLAN_RULES, plane, 3),
    "curated-P04-05": (MIDPOINT_STATEMENT, MIDPOINT_RULES, midpoint, 4),
    "curated-P04-08": (MINIMUM_STATEMENT, MINIMUM_RULES, minimum, 4),
    "curated-V03-01": (OPPOSITE_STATEMENT, OPPOSITE_RULES, opposite, 3),
}
NUMERIC_PREMISES = {
    midpoint: {1: ("Rapport AI/AB", {"operation": "rational", "expected": "1/2"})},
    minimum: {1: ("Pied orthogonal", {"operation": "rational_tuple", "expected": ["2", "0"]})},
    opposite: {1: ("B moins A", {"operation": "rational_tuple", "expected": ["6", "-2"]}),
               2: ("A moins B", {"operation": "rational_tuple", "expected": ["-6", "2"]})},
}


def bound_proof(context, criteria):
    spec = PROOFS.get(context.get("import_key")) if context else None
    if not spec or context.get("exercise_version") != 1 or context.get("rubric_version") != "draft-v0":
        return False
    statement, rules, check, count = spec
    if context.get("statement_latex") != statement or len(criteria) != count:
        return False
    indexed = {item["step_number"]: item for item in criteria}
    if any(indexed.get(number, {}).get("scoring_guidance") != expected
           or indexed[number]["allocated_points"] != Decimal(1)
           or indexed[number].get("sympy_validation_rule")
           for number, (expected, _) in rules.items()):
        return False
    for number, (guidance, rule) in NUMERIC_PREMISES.get(check, {}).items():
        premise = indexed.get(number, {})
        if (premise.get("scoring_guidance") != guidance
                or premise.get("allocated_points") != Decimal(1)):
            return False
        try:
            if json.loads(premise.get("sympy_validation_rule") or "null") != rule:
                return False
        except (TypeError, ValueError):
            return False
    return spec


def proof_evidence(spec, step, entries, established):
    if not spec:
        return False
    _, rules, check, _ = spec
    if step not in rules or not entries:
        return False
    _, dependencies = rules[step]
    return (all(dep in established and established[dep] < entries[0][0] for dep in dependencies)
            and all(check(step, value) for _, value in entries))


def unlabelled_proof(spec, value):
    if spec and spec[2] is opposite:
        claim = re.sub(r"^(?:donc|ainsi)\s+", "", value, flags=re.IGNORECASE)
        if opposite(3, claim):
            return 3, claim
    return None
