import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from grading_rules import grade
from export_curated_drafts import compile_drafts


@pytest.fixture(scope="module")
def catalogue():
    _, exercises = compile_drafts()
    return {row["record_id"]: row for row in exercises}


def evaluate(catalogue, key, text, *, statement_suffix=""):
    row = catalogue["curated-" + key]
    criteria = [{**criterion, "sympy_validation_rule": json.dumps(criterion.get("typed_verification_rule"))}
                for criterion in row["criteria"]]
    context = {"import_key": row["record_id"], "statement_latex": row["statement_latex"] + statement_suffix,
               "exercise_version": 1, "rubric_version": "draft-v0"}
    return grade(criteria, [{"line_number": index, "working_latex": line}
                            for index, line in enumerate(text.splitlines(), 1)], context)


@pytest.mark.parametrize("exercise,text", [
    ("S15-01", "Effectif total = 5+9+6\nLes fréquences = (5/20 ; 9/20 ; 30/100)\nLa somme des fréquences vaut 1"),
    ("S15-03", "L’effectif total = 20\nAngle par unité = 360/20°\nLes angles = (36° ; 72° ; 108° ; 144°)\nSomme des angles = 360°"),
    ("S15-04", "Effectif total = 3+5+2\nLes produits = (24;60;32)\nLa somme des produits vaut 116\nLa moyenne est de 11,6"),
    ("S15-05", "Série ordonnée = (3;3;5;6;8;9;10)\nRang central = 4\nMédiane = 6"),
    ("S15-06", "Rangs centraux = (3;4)\nValeurs centrales = (2;5)\nMédiane = (2+5)/2\nMode = 2"),
    ("S15-08", "Somme du premier groupe = 12*14\nSomme du second groupe = 8*9\nEffectif total = 20\nMoyenne = (168+72)/20"),
    ("S15-10", "Somme totale = 60\nSomme connue = 44\nObservation manquante = 60-44\nMédiane = 12"),
    ("N01-05", "La mantisse vaut 7,2\nExposant de dix = -5\nValeur = 0,000072"),
    ("A02-12", "Bornes des multiples de 6 = (102;198)\nNombre de multiples de 6 = (198-102)/6+1\n"
               "Nombre de multiples communs = 6\nLe nombre recherché vaut 17-6"),
    ("L07-10", "c=2\nSommes a+b et a-b = (4-2;6-2)\nCoefficients a et b = ((2+4)/2;-1)\nImages de 0, 1 et -1 = (2;4;6)"),
    ("E08-08", "Coefficient et constante après addition = (4;8)\nx = 8/4\ny = (7-2)/2\nMembres de droite vérifiés = (7;1)"),
    ("T10-02", "Angle positif en unités de π = 2/3\nAngle symétrique en unités de π = -2/3\nPériode en unités de π = 2"),
    ("X12-07", "Facteurs de longueur et d’aire = (3;3^2)\nLongueur en cm vaut 4*3\nAire en cm² vaut 6*9"),
    ("P13-05", "Le produit scalaire vaut 1\nLes normes = (1;2)\nCosinus = 1/2\nAngle en unités de π = 1/3"),
])
def test_named_working_can_be_finalized(catalogue, exercise, text):
    scores = evaluate(catalogue, exercise, text)
    assert [part["outcome"] for part in scores] == ["EQUIVALENT"] * len(scores)
    assert [part["lines"] for part in scores] == [[i] for i in range(1, len(scores) + 1)]


@pytest.mark.parametrize("addition,expected", [
    ("La moyenne vaut 12", "INCONCLUSIVE"),
    ("Le raisonnement précédent est faux.", "INCONCLUSIVE"),
])
def test_contradiction_cannot_finalize_statistics(catalogue, addition, expected):
    base = "Effectif total = 10\nProduits = (24;60;32)\nSomme des produits = 116\nMoyenne = 11,6"
    assert evaluate(catalogue, "S15-04", base + "\n" + addition)[-1]["outcome"] == expected


def test_numeric_candidates_are_context_bound_and_keep_units(catalogue):
    base = "Effectif total = 10\nProduits = (24;60;32)\nSomme des produits = 116\nMoyenne = 11,6"
    assert evaluate(catalogue, "S15-04", base, statement_suffix=" Nouvelle donnée.")[-1]["outcome"] == "INCONCLUSIVE"
    assert evaluate(catalogue, "S15-04", base + "°")[-1]["outcome"] == "INCONCLUSIVE"
    assert evaluate(catalogue, "T10-02", "Angle positif en unités de π = 2/3°")[0]["outcome"] == "INCONCLUSIVE"
