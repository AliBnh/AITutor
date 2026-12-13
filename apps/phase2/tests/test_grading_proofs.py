from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from grading_rules import grade


PLAN = {
    "import_key": "curated-G14-01",
    "exercise_version": 1,
    "rubric_version": "draft-v0",
    "statement_latex": "A et B sont distincts; C n’est pas sur (AB). Un plan P contient (AB) et C. Un plan Q contient A, B et C. Montrer que P=Q.",
}
MIDPOINT = {
    "import_key": "curated-P04-05",
    "exercise_version": 1,
    "rubric_version": "draft-v0",
    "statement_latex": "A et B se projettent sur une droite d en A′ et B′ distincts, selon une même direction autorisée. I est le milieu de [AB]. Prouver que son projeté est le milieu de [A′B′].",
}
MINIMUM = {
    "import_key": "curated-P04-08",
    "exercise_version": 1,
    "rubric_version": "draft-v0",
    "statement_latex": "Dans un repère orthonormé, M=(2,5) et d est l’axe horizontal. Montrer que la distance de M à un point P quelconque de d est au moins 5, avec égalité pour un seul P.",
}


def rubric(*guidance):
    return [{"step_number": i, "allocated_points": Decimal(1), "scoring_guidance": text,
             "sympy_validation_rule": None} for i, text in enumerate(guidance, 1)]


PLAN_RUBRIC = rubric(
    "A et B appartiennent à P puisque (AB) y est incluse, et C appartient à P. Q contient les trois par hypothèse.",
    "C est extérieur à (AB), donc A,B,C ne sont pas alignés.",
    "Trois points non alignés déterminent un unique plan, donc P=Q.",
)
MIDPOINT_RUBRIC = rubric(
    "Rapport AI/AB",
    "La même direction de projection et A′≠B′ permettent d’appliquer Thalès.",
    "A′I′/A′B′=AI/AB et I′ appartient au segment.",
    "Le point du segment situé à la moitié de sa longueur est son milieu.",
)
MIDPOINT_RUBRIC[0]["sympy_validation_rule"] = '{"operation":"rational","expected":"1/2"}'
MINIMUM_RUBRIC = rubric(
    "Pied orthogonal",
    "Pour P≠H, Pythagore donne MP²=MH²+HP² dans le triangle rectangle.",
    "Si P≠H alors HP²>0 et donc MP>5.",
    "Pour P=H, MP=5 et ce cas est unique.",
)
MINIMUM_RUBRIC[0]["sympy_validation_rule"] = '{"operation":"rational_tuple","expected":["2","0"]}'
PLAN_CERTIFICATE = [
    "Critère 1: {C,B,A} ∈ Q; {B,A,C} ∈ P",
    "Critère 2: C notin (AB); B != A; nonalignes(A,B,C)",
    "Critère 3: Q = P; plan_unique(A,B,C)",
]
MIDPOINT_CERTIFICATE = [
    "Critère 1: 3/6",
    "Critère 2: thales; B′ != A′; meme_direction",
    "Critère 3: I′ ∈ [A′B′]; A′I′/A′B′ = (3-1)/4",
    "Critère 4: milieu(I′,[A′B′]); milieu_par_rapport",
]
MINIMUM_CERTIFICATE = [
    "Critère 1: [2,0]",
    "Critère 2: P≠H; rectangle(MHP,H); MP²=HP²+25",
    "Critère 3: MP>5; HP²>0; P≠H",
    "Critère 4: MH=5; MP=MH; P=H; minimum_unique(H)",
]


def evaluate(context, rules, evidence):
    return grade(rules, [{"line_number": i, "working_latex": line} for i, line in enumerate(evidence, 1)], context)


@pytest.mark.parametrize("context,rules,proof", [
    (PLAN, PLAN_RUBRIC, PLAN_CERTIFICATE),
    (MIDPOINT, MIDPOINT_RUBRIC, MIDPOINT_CERTIFICATE),
    (MINIMUM, MINIMUM_RUBRIC, MINIMUM_CERTIFICATE),
])
def test_valid_proof_awards_each_mark(context, rules, proof):
    results = evaluate(context, rules, proof)
    assert [r["outcome"] for r in results] == ["EQUIVALENT"] * len(rules)
    assert sum(r["score"] for r in results) == len(rules)
    assert [r["lines"] for r in results] == [[i] for i in range(1, len(rules) + 1)]


@pytest.mark.parametrize("evidence,outcomes", [
    ([PLAN_CERTIFICATE[2]], ["INCONCLUSIVE"] * 3),
    ([PLAN_CERTIFICATE[2], *PLAN_CERTIFICATE[:2]], ["EQUIVALENT", "EQUIVALENT", "INCONCLUSIVE"]),
    ([PLAN_CERTIFICATE[0], "Critère 2: C in (AB); A != B; nonalignes(A,B,C)", PLAN_CERTIFICATE[2]],
     ["EQUIVALENT", "INCONCLUSIVE", "INCONCLUSIVE"]),
    ([*PLAN_CERTIFICATE, "Critère 3: P!=Q"], ["EQUIVALENT", "EQUIVALENT", "INCONCLUSIVE"]),
    (["Critère 1: {A,A,C} in P; {A,B,C} in Q", *PLAN_CERTIFICATE[1:]],
     ["INCONCLUSIVE", "EQUIVALENT", "INCONCLUSIVE"]),
])
def test_omissions_bad_premises_and_conflicts_stay_provisional(evidence, outcomes):
    assert [r["outcome"] for r in evaluate(PLAN, PLAN_RUBRIC, evidence)] == outcomes


@pytest.mark.parametrize("changed", [
    {"statement_latex": PLAN["statement_latex"] + " Supposons que C appartienne à (AB)."},
    {"exercise_version": 2},
    {"rubric_version": "phase2-v2"},
    {"import_key": "curated-G14-02"},
])
def test_proof_cannot_transfer_to_a_different_statement_or_revision(changed):
    assert not any(r["score"] for r in evaluate({**PLAN, **changed}, PLAN_RUBRIC, PLAN_CERTIFICATE))


def test_changed_rubric_weight_or_wrong_ratio_never_finalizes_the_proof():
    changed = deepcopy(PLAN_RUBRIC)
    changed[2]["allocated_points"] = Decimal(2)
    assert not any(r["score"] for r in evaluate(PLAN, changed, PLAN_CERTIFICATE))
    wrong = [*MIDPOINT_CERTIFICATE[:2], "Critère 3: I' in [A'B']; A'I'/A'B'=3/4", MIDPOINT_CERTIFICATE[3]]
    assert [r["outcome"] for r in evaluate(MIDPOINT, MIDPOINT_RUBRIC, wrong)] == [
        "EQUIVALENT", "EQUIVALENT", "INCONCLUSIVE", "INCONCLUSIVE"]


def test_minimum_requires_the_off_foot_case_and_a_strict_inequality():
    evidence = list(MINIMUM_CERTIFICATE)
    evidence[2] = "Critère 3: P=H; HP²>0; MP>5"
    assert [r["outcome"] for r in evaluate(MINIMUM, MINIMUM_RUBRIC, evidence)] == [
        "EQUIVALENT", "EQUIVALENT", "INCONCLUSIVE", "INCONCLUSIVE"]
    assert not any(r["score"] for r in evaluate(MINIMUM, MINIMUM_RUBRIC, [evidence[-1]]))
