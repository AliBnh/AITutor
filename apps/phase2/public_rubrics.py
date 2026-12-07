"""Student-facing tasks from the curated catalogue, separate from answer guidance."""
from functools import lru_cache

import pipeline  # noqa: F401
from compile_curated import compile_catalog


PUBLIC_LABELS = {
    "N01-01": ("Classer 0", "Classer −7", "Classer 0,125", "Classer 2/3"),
    "N01-08": ("Premier ensemble à examiner", "Donner un contre-exemple", "Justifier le second ensemble"),
    "N01-09": ("Décaler la virgule", "Soustraire les deux égalités", "Réduire la fraction", "Étudier son écriture décimale"),
    "A02-10": ("Lister les multiples", "Vérifier les conditions", "Identifier une première solution", "Chercher les autres solutions"),
    "V03-01": ("Calculer le vecteur AB", "Calculer le vecteur BA", "Relier les deux vecteurs"),
    "P04-08": ("Identifier le projeté", "Appliquer le théorème de Pythagore", "Comparer les distances", "Étudier le minimum"),
    "E08-06": ("Trouver les points critiques", "Étudier les signes", "Vérifier la première borne", "Vérifier la seconde borne et conclure"),
    "L07-08": ("Utiliser le produit nul", "Première racine", "Seconde racine", "Étudier les multiplicités"),
    "T10-04": ("Comparer les valeurs", "Étudier le domaine des valeurs", "Donner l’ensemble solution"),
    "G14-02": ("Étudier les points communs", "Comparer les directions", "Conclure avec un critère de coplanarité"),
    "G14-04": ("Justifier la première configuration", "Justifier la deuxième configuration", "Justifier la troisième configuration"),
    "G14-06": ("Comparer AE et AB", "Comparer AE et AD", "Appliquer le critère", "Identifier le projeté"),
}


@lru_cache(maxsize=1)
def catalogue_labels():
    return {"curated-" + exercise["record_id"]: exercise
            for chapter in compile_catalog() for exercise in chapter["exercises"]
            if not exercise["evaluation_only"]}


def rubric_labels(exercise, steps):
    source = catalogue_labels().get(exercise["import_key"])
    if (source is None or exercise["version"] != 1 or exercise["rubric_version"] != "draft-v0"
            or source["statement"] != exercise["statementLatex"]):
        return [None] * len(steps)
    published = [(step["stepNumber"], step["allocatedPoints"]) for step in steps]
    expected = [(step["step_number"], step["allocated_points"]) for step in source["criteria"]]
    if published != expected:
        return [None] * len(steps)
    return PUBLIC_LABELS.get(source["record_id"], tuple(step["scoring_guidance"]
                                                       for step in source["criteria"]))
