"""
Extract rubric criteria candidates from correction documents.

CRITICAL (HANDOFF.md / data-needs-matrix): Alloschool corrections are NOT
official barèmes. Every extracted criterion is a IMPORTED_DRAFT requiring
Professor validation before publication. Criteria without a real point
allocation in the source get a provisional equal split, explicitly marked.
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

POINTS_MARKER = re.compile(r"(?i)(?:[\(\[]?\s*(\d+(?:[.,]\d+)?)\s*(?:pts?|points?)\s*[\)\]]?)|"
                           r"(?:/\s*(\d+(?:[.,]\d+)?)\s*$)")
STEP_SPLIT = re.compile(r"(?im)^\s*(?:\d+[\.\)]\s|[a-z]\)\s|—\s|-\s)")


def extract_rubric_candidates(solution_text: str, total_points: float = None) -> list:
    """
    Parse solution text into ordered criteria with point allocations where
    the source shows them. Returns list of IMPORTED_DRAFT criteria dicts.
    """
    if not solution_text or not solution_text.strip():
        return []

    # split into logical steps
    raw_steps = [s.strip() for s in STEP_SPLIT.split(solution_text) if s.strip()]
    if not raw_steps:
        raw_steps = [solution_text.strip()]

    steps = []
    remaining_text = solution_text
    for chunk in raw_steps:
        # find point markers in the chunk
        pts = None
        for m in POINTS_MARKER.finditer(chunk):
            for g in m.groups():
                if g:
                    pts = float(g.replace(",", "."))
                    break
            if pts is not None:
                break
        steps.append({"text": chunk[:400], "points": pts})

    # total: use source total if given, else sum found, else None
    found_total = sum(s["points"] or 0 for s in steps)
    if total_points is None:
        if found_total > 0:
            total_points = found_total
        else:
            total_points = 20.0  # conventional Moroccan scale — PROVISIONAL

    # allocate: explicit points win; unmarked steps share the remainder equally
    marked = [s for s in steps if s["points"]]
    unmarked = [s for s in steps if not s["points"]]
    used = sum(s["points"] for s in marked)
    remainder = max(0.0, total_points - used)
    per_unmarked = round(remainder / len(unmarked), 2) if unmarked else 0.0

    criteria = []
    for i, s in enumerate(steps, 1):
        pts = s["points"] or per_unmarked
        if pts <= 0:
            continue
        criteria.append({
            "step_number": i,
            "description": s["text"][:200],
            "expected_result_latex": "",
            "sympy_validation_rule": None,   # NARRATIVE until authored
            "applicability": "NARRATIVE",
            "allocated_points": pts,
            "source": "IMPORTED_DRAFT",
            "points_from_source": s["points"] is not None,
        })
    return criteria


def rubric_is_draft_only(criteria: list) -> bool:
    """All imported criteria are drafts — Professor must author the real barème."""
    return all(c.get("source") == "IMPORTED_DRAFT" for c in criteria)
