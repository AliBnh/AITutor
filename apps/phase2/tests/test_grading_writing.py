from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from grading_rules import grade
from grading_writing import DIVISIBILITY, PROJECTION


def setup(exercise, statement, items):
    context = {"import_key": exercise, "statement_latex": statement,
               "exercise_version": 1, "rubric_version": "draft-v0"}
    rubric = [{"step_number": n, "allocated_points": 1, "scoring_guidance": guidance,
               "sympy_validation_rule": result}
              for n, (guidance, result) in enumerate(items, 1)]
    return context, rubric


PROJECTION_CONTEXT, PROJECTION_RUBRIC = setup("curated-P04-07", PROJECTION, [
    ("Rapport AM/AB", '{"operation":"rational","expected":"1/4"}'),
    ("La projection parallèle conserve la proportion sur le segment.", None),
    ("Quart de 8, en cm", '{"operation":"rational","expected":"2"}'),
    ("Reste du segment, en cm", '{"operation":"rational","expected":"6"}'),
])
DIV_CONTEXT, DIV_RUBRIC = setup("curated-A02-03", DIVISIBILITY, [
    ("Identifier la partie connue de la somme des chiffres, 11, puis écrire 11+x.",
     '{"operation":"rational","expected":"11"}'),
    ("Le seul multiple de 9 entre 11 et 20 est 18, donc x=7.", '{"operation":"rational","expected":"7"}'),
    ("Écarter la divisibilité par 2, car le dernier chiffre 5 est impair.", None),
    ("Confirmer la divisibilité par 5, car le dernier chiffre est 5.", None),
])
PROJECTION_WRITING = [
    "AM / AB = 3/12.",
    "La projection parallèle conserve les rapports sur un segment.",
    "Donc A′M′ = 8/4 cm.",
    "Ainsi M′B′ = 8-2 cm.",
]
DIV_WRITING = [
    "Somme des chiffres connus = 4+2+5.",
    "Donc x = 18-11.",
    "Le nombre n’est pas divisible par 2, car 5 est impair.",
    "Le nombre est divisible par 5 puisqu'il se termine par 5.",
]


def evaluate(context, rubric, lines):
    return grade(rubric, [{"line_number": n, "working_latex": line} for n, line in enumerate(lines, 1)], context)


@pytest.mark.parametrize("context,rubric,writing", [
    (PROJECTION_CONTEXT, PROJECTION_RUBRIC, PROJECTION_WRITING),
    (DIV_CONTEXT, DIV_RUBRIC, DIV_WRITING),
])
def test_named_working_preserves_real_evidence_line_numbers(context, rubric, writing):
    result = evaluate(context, rubric, writing)
    assert [part["score"] for part in result] == [1, 1, 1, 1]
    assert [part["lines"] for part in result] == [[1], [2], [3], [4]]


def test_contradiction_in_a_second_named_result_cannot_be_ignored():
    result = evaluate(PROJECTION_CONTEXT, PROJECTION_RUBRIC, [*PROJECTION_WRITING, "A'M' = 6 cm"])
    assert result[2]["outcome"] == "INCONCLUSIVE"
    assert result[2]["lines"] == [3, 5]


@pytest.mark.parametrize("unsupported", [
    "Je ne prétends pas que A'M' = 2 cm.",
    "La projection parallèle conserve les angles, contrairement aux rapports.",
])
def test_extra_unrecognized_claim_blocks_automatic_inference(unsupported):
    result = evaluate(PROJECTION_CONTEXT, PROJECTION_RUBRIC, [*PROJECTION_WRITING, unsupported])
    assert all(part["outcome"] == "INCONCLUSIVE" for part in result)


def test_same_words_cannot_transfer_to_a_revised_exercise():
    result = evaluate({**DIV_CONTEXT, "exercise_version": 2}, DIV_RUBRIC, DIV_WRITING)
    assert all(part["outcome"] == "INCONCLUSIVE" for part in result)
