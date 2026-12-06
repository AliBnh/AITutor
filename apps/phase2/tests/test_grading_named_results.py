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
    ("D06-02", "Pente = (8-2)/(3-1); ordonnée à l’origine = 2-3; y = 3x−1"),
    ("T10-05", "Représentant et période en unités de π = (-1/4;1); premier angle en unités de π = 3/4; second angle en unités de π = 7/4"),
    ("T10-06", "Décalage et période en unités de π = (0;2); borne inférieure en unités de π = 0; borne supérieure en unités de π = 2"),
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
    expected_lines = [[1]] * len(scores) if "\n" not in text else [[i] for i in range(1, len(scores) + 1)]
    assert [part["lines"] for part in scores] == expected_lines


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


def test_one_line_can_supply_several_checked_claims(catalogue):
    working = "Effectif total = 4+6; Produits = (6*4;12*5;16*2) = (24;60;32); Somme des produits = 116; Moyenne = 11,6"
    result = evaluate(catalogue, "S15-04", working)
    assert [(part["outcome"], part["lines"]) for part in result] == [("EQUIVALENT", [1])] * 4


def test_a_matching_final_tuple_cannot_hide_a_false_equality(catalogue):
    working = "Produits = (25;60;32) = (24;60;32)"
    assert evaluate(catalogue, "S15-04", working)[1]["outcome"] == "INCONCLUSIVE"


@pytest.mark.parametrize("addition", ["Moyenne = 12", "Le résultat est faux."])
def test_unresolved_or_conflicting_clauses_do_not_finalize(catalogue, addition):
    working = "Effectif total = 10; Produits = (24;60;32); Somme des produits = 116; Moyenne = 11,6"
    assert evaluate(catalogue, "S15-04", working + "; " + addition)[-1]["outcome"] == "INCONCLUSIVE"


@pytest.mark.parametrize("exercise,working,unresolved", [
    ("N01-02", "Fraction irréductible = 18/48 = 3/8; écriture décimale = 0,375", {2}),
    ("P04-01", "Projeté de A = (-3;0); projeté de B = (2,0)", {1}),
    ("F11-02", "Racine négative = -3; antécédents = {3;−3}", {1}),
    ("X12-01", "Image de A = (1-3,-4+2) = (-2,-2); A′−A = (-3;2)", {1}),
    ("P13-01", "Produits des composantes = (2×4;−3×5); produit scalaire = 8−15", {1}),
])
def test_named_exact_values_do_not_supply_omitted_justification(catalogue, exercise, working, unresolved):
    results = evaluate(catalogue, exercise, working)
    assert {result["step_number"] for result in results if result["outcome"] == "INCONCLUSIVE"} == unresolved
    assert all(result["outcome"] == "EQUIVALENT" for result in results if result["step_number"] not in unresolved)
