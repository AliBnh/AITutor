import json, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path
sys.path.insert(0, "structurer")
from difficulty_tagger import ADVANCED_PAT, INTERMEDIATE_PAT, FOUNDATIONAL_PAT, SUBQUESTION_SPLIT, tag_difficulty

exercises = [json.loads(l) for l in
             Path("staging/normalized/norm-0.3/exercises.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
ch7 = [ex for ex in exercises if "CH7_POLYNOMIALS" in (ex.get("skill_codes") or [])]

GT = {
    "𝑥+ 3 et": "INTERMEDIATE",
    "Exercices d'application": "INTERMEDIATE",
    "Tronc-commun": "INTERMEDIATE",
    "Série:Polynômes": "INTERMEDIATE",
    "Exercice 01": "INTERMEDIATE",
    "Exercice 02": "INTERMEDIATE",
    "Exercice 03": "INTERMEDIATE",
    "Exercice 04": "INTERMEDIATE",
    "Exercice 05": "INTERMEDIATE",
    "Exercice 06": "INTERMEDIATE",
    "Exercice 07": "INTERMEDIATE",
    "Exercice 08": "ADVANCED",
    "Exercice 09": "ADVANCED",
    "Exercice 10": "ADVANCED",
}

for ex in ch7:
    stmt = (ex.get("statement_latex") or "").replace("\n", " ").strip()
    expected = None
    for pfx, lbl in GT.items():
        if stmt.startswith(pfx):
            expected = lbl; break
    if not expected:
        continue
    got = tag_difficulty(stmt, "").value
    if got != expected:
        # find triggering pattern
        adv_m = ADVANCED_PAT.search(stmt)
        print(f"WRONG expected={expected} got={got}")
        print(f"  stmt[0:80]: {stmt[:80]}")
        if adv_m:
            print(f"  ADVANCED match: {adv_m.group()!r} at {adv_m.start()}")
        n_subq = len(SUBQUESTION_SPLIT.findall(stmt))
        print(f"  subq count: {n_subq}")
        print()
