import json, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path
sys.path.insert(0, "structurer")
from difficulty_tagger import tag_difficulty

exercises = [json.loads(l) for l in
             Path("staging/normalized/norm-0.3/exercises.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
ch7 = [ex for ex in exercises if "CH7_POLYNOMIALS" in (ex.get("skill_codes") or [])]

GT = {
    "𝑥+ 3": "INTERMEDIATE",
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
    matched_pfx = None
    for pfx, lbl in GT.items():
        if stmt.startswith(pfx):
            expected = lbl
            matched_pfx = pfx
            break
    if not expected:
        continue
    got = tag_difficulty(stmt, "").value
    mark = "OK " if got == expected else "WRONG"
    print(f"{mark} expect={expected:12s} got={got:12s} pfx={matched_pfx!r}")
    print(f"      stmt[0:70]: {stmt[:70]!r}")
