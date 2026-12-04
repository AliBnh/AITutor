import sys, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

exercises = [json.loads(l) for l in
             Path("staging/normalized/norm-0.3/exercises.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
ch7 = [ex for ex in exercises if 7 in (ex.get("chapter_ids") or [])]
for i, ex in enumerate(ch7[:22]):
    print(f"{i+1:2d}. {ex['source_url'][-60:]}")
    print(f"    locator: {ex.get('locator', {}).get('pages', [])[:6]}")
