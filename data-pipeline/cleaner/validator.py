"""Pydantic-based validation of every normalized record before structuring."""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "structurer"))
from schema import (ScrapedChapter, ScrapedSkill, ScrapedCourseSummary,
                    ScrapedExercise, ScrapedFigure)

from pydantic import ValidationError

RECORD_MODELS = {
    "chapter": ScrapedChapter,
    "skill": ScrapedSkill,
    "course_summary": ScrapedCourseSummary,
    "exercise": ScrapedExercise,
    "figure": ScrapedFigure,
}


def validate_record(record: dict) -> dict:
    """Validate one normalized record against its Pydantic model.
    Returns {valid, errors: [{loc, msg}], quarantine_reason}."""
    rtype = record.get("record_type")
    model = RECORD_MODELS.get(rtype)
    if model is None:
        return {"valid": False, "record_type": rtype,
                "errors": [{"loc": "record_type", "msg": f"unknown record type {rtype!r}"}],
                "quarantine_reason": "UNKNOWN_TYPE"}
    try:
        model.model_validate(record)
        return {"valid": True, "errors": []}
    except ValidationError as e:
        errors = [{"loc": ".".join(str(p) for p in err["loc"]),
                   "msg": err["msg"]} for err in e.errors()]
        # map to a quarantine reason
        fields = {err["loc"][0] for err in e.errors()}
        if "statement_latex" in fields or "concept_summary_latex" in fields:
            reason = "EMPTY_CONTENT"
        elif "skill_codes" in fields:
            reason = "MISSING_SKILLS"
        elif "solution_latex" in fields:
            reason = "MISSING_SOLUTION"
        else:
            reason = "SCHEMA_INVALID"
        return {"valid": False, "errors": errors, "quarantine_reason": reason}


def check_rubric_total(exercise: dict) -> dict:
    """Rubric criteria points must sum exactly to total_points > 0 (§0.8)."""
    criteria = exercise.get("criteria") or []
    total = exercise.get("total_points") or 0
    if not criteria:
        return {"valid": False, "reason": "NO_CRITERIA",
                "detail": "exercise has no rubric criteria"}
    if total <= 0:
        return {"valid": False, "reason": "TOTAL_NOT_POSITIVE",
                "detail": f"total_points={total}"}
    s = sum(float(c.get("allocated_points", 0)) for c in criteria)
    if abs(s - float(total)) > 1e-9:
        return {"valid": False, "reason": "POINTS_MISMATCH",
                "detail": f"criteria sum {s} != total {total}"}
    return {"valid": True, "reason": None, "detail": f"ok, {len(criteria)} criteria, {s} pts"}
