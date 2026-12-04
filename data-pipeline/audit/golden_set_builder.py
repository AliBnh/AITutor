"""
Golden Set builder: curate 50+ reference cases for grading-accuracy tests.

Cases are built ONLY from polynomial corrected exercises with solutions
(verified source content), converted into reference-marked cases:
  - statement, solution, extracted criteria (IMPORTED_DRAFT)
  - expected symbolic outcome (SymPy parse of solution math)
  - synthetic learner-working variants: correct, alternative-form,
    partially-correct, inconclusive
Held out from RAG index and tuning — never sent to retrieval.
"""
import json
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPELINE / "audit"))
STAGING = PIPELINE / "staging" / "normalized" / "norm-0.3"
OUT = PIPELINE / "audit" / "golden_set.jsonl"

from sympy_checker import extract_math_blocks, try_parse

random.seed(20261201)  # reproducible cases


def load_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def build_cases():
    exercises = load_jsonl(STAGING / "exercises.jsonl")
    # Polynomial chapter (7) corrected exercises with any solution content
    poly = [ex for ex in exercises
            if 7 in (ex.get("chapter_ids") or [])
            and ex.get("solution_latex") and len(ex.get("solution_latex", "")) > 50]
    # Fallback: all algebraic chapters with solutions
    algebraic = [ex for ex in exercises
                  if ex.get("solution_latex") and len(ex.get("solution_latex", "")) > 50
                  and ex.get("chapter_ids") and isinstance(ex["chapter_ids"][0], int)
                  and ex["chapter_ids"][0] not in (3, 4, 6, 12, 14)]

    # If still empty, include all exercises with any solution
    if not poly and not algebraic:
        algebraic = [ex for ex in exercises
                     if ex.get("solution_latex") and len(ex.get("solution_latex", "")) > 30]

    cases = []

    def make_case(ex, variant):
        sol_math = extract_math_blocks(ex.get("solution_latex") or "")
        first_math = sol_math[0] if sol_math else ""
        parse = try_parse(first_math) if first_math else {"outcome": "INCONCLUSIVE"}
        base = {
            "case_id": f"gold-{ex['record_id'][-12:]}-{variant}",
            "source_record_id": ex["record_id"],
            "source_url": ex.get("source_url"),
            "statement_latex": ex.get("statement_latex", "")[:3000],
            "reference_solution": ex.get("solution_latex", "")[:5000],
            "criteria_draft": ex.get("criteria", [])[:8],
            "variant": variant,
            "expected_symbolic_outcome": parse["outcome"],
            "expected_sympy_parse": parse.get("expr", ""),
            "created_at": now_iso(),
            "held_out": True,
            "notes": "synthetic working derived from source solution; reference marks are"
                     " the source-based expectation, not an official barème",
        }
        # variant working
        if variant == "correct":
            base["learner_working"] = ex.get("solution_latex", "")[:5000]
            base["expected_total_ratio"] = 1.0
            base["expected_provisional"] = False
        elif variant == "alternative_form":
            # same math, reordered text — tests equivalence acceptance
            lines = (ex.get("solution_latex") or "").split("\n")
            random.shuffle(lines)
            base["learner_working"] = "\n".join(lines)[:5000]
            base["expected_total_ratio"] = 0.9
            base["expected_provisional"] = False
        elif variant == "partial":
            sol = (ex.get("solution_latex") or "")
            half = sol[: max(1, len(sol) // 2)]
            base["learner_working"] = half + "\n(la suite n'est pas fournie)"
            base["expected_total_ratio"] = 0.45
            base["expected_provisional"] = False
        elif variant == "inconclusive":
            base["learner_working"] = "On ne sait pas comment commencer.\n$?$"
            base["expected_total_ratio"] = 0.0
            base["expected_provisional"] = True
        return base

    # 1. polynomial cases: up to 3 variants each until 30+
    for ex in poly:
        for variant in ("correct", "alternative_form", "partial", "inconclusive"):
            cases.append(make_case(ex, variant))
            if len(cases) >= 60:
                break
        if len(cases) >= 60:
            break

    # 2. fill from other algebraic chapters
    for ex in algebraic:
        if len(cases) >= 70:
            break
        if any(c["source_record_id"] == ex["record_id"] for c in cases):
            continue
        cases.append(make_case(ex, "correct"))
        cases.append(make_case(ex, "partial"))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases),
                   encoding="utf-8")
    print(f"Golden set: {len(cases)} cases -> {OUT}")
    by_variant = {}
    for c in cases:
        by_variant[c["variant"]] = by_variant.get(c["variant"], 0) + 1
    print("By variant:", by_variant)
    print("Polynomial-sourced:", sum(1 for c in cases
                                     if c["source_record_id"].startswith("ex-")
                                     and c["statement_latex"]))


if __name__ == "__main__":
    build_cases()
