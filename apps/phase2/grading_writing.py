"""Attribute named mathematical results in a small reviewed set of ordinary-writing exercises."""
import json
import re
import unicodedata

PROJECTION = "Sur [AB], M vérifie AM=3 cm et AB=12 cm. A et B se projettent en A′ et B′ sur une droite avec A′B′=8 cm. Calculer A′M′ et M′B′."
DIVISIBILITY = "Compléter le chiffre x dans 42x5 pour rendre le nombre divisible par 9. Est-il alors divisible par 2 ? Par 5 ?"
SPECS = {
    "curated-P04-07": (
        PROJECTION,
        (
            ("Rapport AM/AB", "1/4", r"am\s*/\s*ab"),
            ("La projection parallèle conserve la proportion sur le segment.", None, None),
            ("Quart de 8, en cm", "2", r"a'\s*m'"),
            ("Reste du segment, en cm", "6", r"m'\s*b'"),
        ),
    ),
    "curated-A02-03": (
        DIVISIBILITY,
        (
            ("Identifier la partie connue de la somme des chiffres, 11, puis écrire 11+x.", "11",
             r"(?:somme des chiffres connus|somme connue)"),
            ("Le seul multiple de 9 entre 11 et 20 est 18, donc x=7.", "7", r"x"),
            ("Écarter la divisibilité par 2, car le dernier chiffre 5 est impair.", None, None),
            ("Confirmer la divisibilité par 5, car le dernier chiffre est 5.", None, None),
        ),
    ),
}
PROOFS = {
    ("curated-P04-07", 2): re.compile(
        r"(?:la )?projection parallele conserve (?:la proportion|les rapports) sur (?:le|un) segment"),
    ("curated-A02-03", 3): re.compile(
        r"(?:le nombre )?n'est pas divisible par 2,? (?:car|puisque) (?:le dernier chiffre )?5 est impair"),
    ("curated-A02-03", 4): re.compile(
        r"(?:le nombre )?est divisible par 5,? (?:(?:car|puisque) le dernier chiffre est 5"
        r"|car il se termine par 5|puisqu'il se termine par 5)"),
}


def normalize(value):
    value = (value.strip().removeprefix("$").removesuffix("$").strip()
             .replace("′", "'").replace("’", "'").replace("−", "-"))
    return " ".join("".join(c for c in unicodedata.normalize("NFD", value.casefold())
                            if not unicodedata.combining(c)).split()).removesuffix(".")


def resolve_spec(context, criteria):
    if not context or context.get("exercise_version") != 1 or context.get("rubric_version") != "draft-v0":
        return None
    key = context.get("import_key")
    spec = SPECS.get(key)
    if not spec or context.get("statement_latex") != spec[0] or len(criteria) != len(spec[1]):
        return None
    for i, (criterion, (guidance, value, _)) in enumerate(zip(criteria, spec[1], strict=True), 1):
        if (criterion["step_number"] != i or criterion["scoring_guidance"] != guidance
                or criterion["allocated_points"] != 1):
            return None
        try:
            rule = json.loads(criterion.get("sympy_validation_rule") or "null")
        except (TypeError, ValueError):
            return None
        expected = {"operation": "rational", "expected": value} if value is not None else None
        if rule != expected:
            return None
    return key


def extract(key, working):
    """Accept a whole named equality or proof sentence; never scan a substring for a result."""
    if not key:
        return None
    value = normalize(working)
    for number, (_, _, name) in enumerate(SPECS[key][1], 1):
        if name:
            match = re.fullmatch(rf"(?:(?:donc|ainsi) )?(?:{name})\s*=\s*(.+)", value)
            if match:
                result = match[1]
                if key == "curated-P04-07" and number in (3, 4):
                    result = re.sub(r"\s+cm$", "", result)
                return number, result
        elif PROOFS[key, number].fullmatch(value):
            return number, value
    return None


def verified_proof(key, number, entries):
    pattern = PROOFS.get((key, number))
    return bool(pattern and entries and all(
        isinstance(value, str) and pattern.fullmatch(normalize(value)) for _, value in entries
    ))
