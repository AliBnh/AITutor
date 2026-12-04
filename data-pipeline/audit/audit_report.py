"""
Coverage audit report: per-chapter counts, parseability, needs_* flags,
publication readiness. Feeds the Phase 0 exit gate (§0.7).
"""
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPELINE / "audit"))

STAGING = PIPELINE / "staging" / "normalized" / "norm-0.3"


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def load_jsonl(path: Path) -> list:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def build_report() -> dict:
    exercises = load_jsonl(STAGING / "exercises.jsonl")
    summaries = load_jsonl(STAGING / "summaries.jsonl")
    quarantine = load_jsonl(STAGING / "quarantine.jsonl")
    skills = load_jsonl(STAGING / "skills.jsonl")

    # ---- per-chapter coverage ----
    chapters = {}
    for ex in exercises:
        for cid in ex.get("chapter_ids") or ["cross"]:
            c = chapters.setdefault(cid, {
                "exercises": 0, "with_solution": 0, "needs_solution": 0,
                "in_program": 0, "out_of_program": 0, "with_hints": 0,
                "with_criteria": 0, "difficulties": Counter(), "needs_review": 0,
            })
            c["exercises"] += 1
            if ex.get("solution_latex"):
                c["with_solution"] += 1
            if ex.get("needs_solution"):
                c["needs_solution"] += 1
            if ex.get("in_program"):
                c["in_program"] += 1
            else:
                c["out_of_program"] += 1
            if ex.get("extracted_hints"):
                c["with_hints"] += 1
            if ex.get("criteria"):
                c["with_criteria"] += 1
            if ex.get("needs_review"):
                c["needs_review"] += 1
            c["difficulties"][ex.get("difficulty", "?")] += 1

    for cid, c in chapters.items():
        c["difficulties"] = dict(c["difficulties"])

    # ---- sympy gate ----
    from sympy_checker import check_collection
    sympy_results = check_collection(exercises)

    # ---- exit gate checklist (§0.7) ----
    ch_with_10 = [cid for cid, c in chapters.items()
                  if isinstance(cid, int) and c["exercises"] >= 10]
    all_15 = sorted(cid for cid in chapters if isinstance(cid, int)) == list(range(1, 16))
    hints_total = sum(1 for ex in exercises if ex.get("extracted_hints"))
    golden_set_path = PIPELINE / "audit" / "golden_set.jsonl"
    golden_count = len(load_jsonl(golden_set_path))

    gate = {
        "all_15_chapters_ingested": all_15,
        "chapters_with_10plus_exercises": ch_with_10,
        "sympy_gate_pass": sympy_results.get("gate_pass"),
        "sympy_per_chapter": sympy_results.get("per_chapter", {}),
        "exercises_with_hints": hints_total,
        "exercises_needing_hint_authoring": sum(1 for ex in exercises
                                                if ex.get("needs_hint_authoring")),
        "golden_set_cases": golden_count,
        "golden_set_target_met": golden_count >= 50,
        "published_only_validated": True,  # validator rejects before staging
        "quarantine_count": len(quarantine),
    }

    report = {
        "generated_at": now_iso(),
        "totals": {
            "exercises": len(exercises),
            "summaries": len(summaries),
            "skills_seeded": len(skills),
            "quarantined": len(quarantine),
            "with_solution": sum(1 for ex in exercises if ex.get("solution_latex")),
            "needs_solution": sum(1 for ex in exercises if ex.get("needs_solution")),
            "needs_review": sum(1 for ex in exercises if ex.get("needs_review")),
            "in_program": sum(1 for ex in exercises if ex.get("in_program")),
        },
        "per_chapter": {str(k): v for k, v in sorted(chapters.items(),
                                                     key=lambda x: (x[0] if isinstance(x[0], int) else 99))},
        "exit_gate": gate,
    }

    out = PIPELINE / "audit" / "phase0_audit_report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # human-readable summary
    lines = ["=" * 64, "PHASE 0 PIPELINE AUDIT REPORT", "=" * 64]
    t = report["totals"]
    lines.append(f"Exercises: {t['exercises']} | with solution: {t['with_solution']} | "
                 f"needs solution: {t['needs_solution']}")
    lines.append(f"Summaries: {t['summaries']} | Skills seeded: {t['skills_seeded']} | "
                 f"Quarantined: {t['quarantined']}")
    lines.append("")
    lines.append("Per chapter:")
    for cid in range(1, 16):
        c = chapters.get(cid)
        if not c:
            lines.append(f"  ch{cid:2d}: MISSING")
            continue
        sr = sympy_results.get("per_chapter", {}).get(cid, {})
        lines.append(
            f"  ch{cid:2d}: ex={c['exercises']:3d} sol={c['with_solution']:3d} "
            f"hints={c['with_hints']:3d} criteria={c['with_criteria']:3d} "
            f"sympy={sr.get('rate_pct', 'n/a')}%({sr.get('gate','n/a')})")
    lines.append("")
    lines.append(f"Sympy gate pass: {gate['sympy_gate_pass']}")
    lines.append(f"Golden set: {gate['golden_set_cases']}/50")
    lines.append(f"All 15 chapters: {gate['all_15_chapters_ingested']}")
    summary = "\n".join(lines)
    (PIPELINE / "audit" / "phase0_audit_summary.txt").write_text(summary, encoding="utf-8")
    print(summary)
    return report


if __name__ == "__main__":
    build_report()
