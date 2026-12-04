"""
Evaluate the recalibrated difficulty tagger against hand-labeled ch7
ground truth. The labels were assigned by statement review (2026-12-01);
only genuine polynomial exercise-bank items are included (course-content
misextractions excluded).
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPELINE / "structurer"))
from difficulty_tagger import tag_difficulty
from schema import DifficultyLevel

# Hand labels by record_id prefix (title start) — from the statement review.
GROUND_TRUTH = {
    "Déterminer parmi les expressions": "FOUNDATIONAL",
    "Déterminer le quotient et le reste": "INTERMEDIATE",
    "Série:Polynômes                         On considère le polynôme": "INTERMEDIATE",
    "Série:Polynômes                         On pose": "INTERMEDIATE",
    "Exercice 01:": "INTERMEDIATE",      # calcul mental + racine
    "Exercice 02:": "INTERMEDIATE",      # déterminer P de second degré
    "Exercice 03:": "INTERMEDIATE",      # P(1)=0, déterminer a b c
    "Exercice 04:": "INTERMEDIATE",      # division euclidienne
    "Exercice 05:": "INTERMEDIATE",      # division euclidienne
    "Exercice 06:": "INTERMEDIATE",      # calculer P(1) P(2)...
    "Exercice 07:": "INTERMEDIATE",      # vérifier racine + factoriser
    "Exercice 08:": "ADVANCED",          # soit n entier, paramétrique
    "Exercice 09:": "ADVANCED",          # racine double
    "Exercice 10:": "ADVANCED",          # racines α β γ
    "𝑥+ 3 et 𝑥+ 5 avec": "INTERMEDIATE",  # volume, montrer que V(x)
    "Tronc-commun scienceSérie 1": "INTERMEDIATE",  # quotient/reste
}


def main():
    exercises = [json.loads(l) for l in
                 (PIPELINE / "staging" / "normalized" / "norm-0.3" / "exercises.jsonl")
                 .read_text(encoding="utf-8").splitlines() if l.strip()]

    # Restrict to genuine ch7 (polynomial) records: skill is CH7_POLYNOMIALS
    ch7 = [ex for ex in exercises
           if "CH7_POLYNOMIALS" in (ex.get("skill_codes") or [])]

    matched, correct = 0, 0
    confusion = {}
    for ex in ch7:
        stmt = (ex.get("statement_latex") or "").strip()
        expected = None
        for prefix, label in GROUND_TRUTH.items():
            if stmt.startswith(prefix[:40]):
                expected = label
                break
        if not expected:
            continue
        matched += 1
        got = tag_difficulty(stmt, "").value
        ok = got == expected
        correct += ok
        confusion.setdefault((expected, got), []).append(ex["record_id"][:12])

    print(f"ch7 records: {len(ch7)}")
    print(f"Matched ground-truth items: {matched}")
    if matched:
        print(f"Correct: {correct} ({100*correct/matched:.1f}%)")
    for (exp, got), ids in sorted(confusion.items()):
        mark = "OK " if exp == got else "MISS"
        print(f"  {mark} expected={exp:13s} got={got:13s} n={len(ids)}")

    # Also show what the full-corpus distribution becomes
    from collections import Counter
    dist = Counter(tag_difficulty(ex.get("statement_latex") or "",
                                  "devoir" if "devoir" in (ex.get("title") or "").lower()
                                  else "").value
                   for ex in exercises)
    print("\nFull-corpus distribution with new rules (approx):", dict(dist))


if __name__ == "__main__":
    main()
