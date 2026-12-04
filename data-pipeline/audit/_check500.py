import json, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path
sys.path.insert(0, "structurer")
from difficulty_tagger import ADVANCED_PAT_EARLY

exercises = [json.loads(l) for l in
             Path("staging/normalized/norm-0.3/exercises.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
ch7 = [ex for ex in exercises if "CH7_POLYNOMIALS" in (ex.get("skill_codes") or [])]

for ex in ch7:
    stmt = (ex.get("statement_latex") or "").replace("\n", " ")
    head = stmt[:500]
    m = ADVANCED_PAT_EARLY.search(head)
    if m:
        print(f"match={m.group()!r} at pos {m.start()}")
        print(f"  head: {head[:m.start()+40]!r}")
        print()
