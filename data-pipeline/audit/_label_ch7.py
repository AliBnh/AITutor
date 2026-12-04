import sys, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

exercises = [json.loads(l) for l in
             Path("staging/normalized/norm-0.3/exercises.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
ch7 = [ex for ex in exercises if 7 in (ex.get("chapter_ids") or [])]
print("ch7 exercises:", len(ch7))
for i, ex in enumerate(ch7):
    stmt = (ex.get("statement_latex") or "").replace("\n", " ")[:120]
    has_sol = "SOL" if ex.get("solution_latex") else "---"
    d = ex["difficulty"][:4]
    print(f"{i+1:2d}. [{d}|{has_sol}] {stmt}")
