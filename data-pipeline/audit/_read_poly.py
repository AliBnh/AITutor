import json, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

exercises = [json.loads(l) for l in
             Path("staging/normalized/norm-0.3/exercises.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
ch7 = [ex for ex in exercises if "CH7_POLYNOMIALS" in (ex.get("skill_codes") or [])]

# Show exercises with actual content (not header noise)
useful = [ex for ex in ch7 if len((ex.get("statement_latex") or "")) > 80
          and "Prof" not in (ex.get("statement_latex") or "")[:30]
          and "Résumé" not in (ex.get("statement_latex") or "")[:30]
          and "Leçon" not in (ex.get("statement_latex") or "")[:30]]

print(f"Useful ch7 exercises: {len(useful)}")
for i, ex in enumerate(useful):
    stmt = (ex.get("statement_latex") or "").replace("\n", " ")
    sol  = (ex.get("solution_latex") or "").replace("\n", " ")
    print(f"\n--- Exercise {i+1} ---")
    print(f"Record ID : {ex['record_id']}")
    print(f"Title     : {ex.get('title','')[:80]}")
    print(f"Difficulty: {ex.get('difficulty')}")
    print(f"Statement : {stmt[:300]}")
    if sol:
        print(f"Solution  : {sol[:300]}")
