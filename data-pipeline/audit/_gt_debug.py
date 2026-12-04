import json, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

exercises = [json.loads(l) for l in
             (Path("staging/normalized/norm-0.3/exercises.jsonl")).read_text(encoding="utf-8").splitlines()
             if l.strip()]
ch7 = [ex for ex in exercises if "CH7_POLYNOMIALS" in (ex.get("skill_codes") or [])]

# Show the first 50 chars of each statement so we can tune prefixes
for ex in ch7:
    stmt = (ex.get("statement_latex") or "").replace("\n", " ").strip()[:60]
    print(repr(stmt))
