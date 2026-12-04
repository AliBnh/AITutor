"""Ingest the 10 exemplar polynomial rubrics into PostgreSQL as AI_DRAFT rubric_steps.
Idempotent via import_key (rubric_id + step_number)."""
import json
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPELINE / "state"))

from sqlalchemy import create_engine, text
from url_registry import Registry

DB_URL = "postgresql://aitutor:aitutor_dev_password@localhost:5433/aitutor"
RUBRIC_VERSION = "poc-v1"

rubrics = json.loads((PIPELINE / "audit" / "polynomial_rubrics.json").read_text(encoding="utf-8"))

def clean(v):
    if not isinstance(v, str):
        return v
    return "".join(ch for ch in v if ch >= " " or ch in "\n\r\t")

engine = create_engine(DB_URL)
reg = Registry()
inserted = skipped = 0

with engine.begin() as conn:
    for rb in rubrics:
        ex_key = rb["exercise_record_id"]
        ex_id = conn.execute(text(
            "SELECT id FROM content.exercises WHERE import_key = :k"),
            {"k": ex_key}).scalar()
        if not ex_id:
            print(f"  SKIP {rb['rubric_id']}: exercise {ex_key} not found in DB")
            skipped += 1
            continue

        # update difficulty if rubric corrects it
        conn.execute(text(
            "UPDATE content.exercises SET difficulty = :d, total_points = :tp, "
            "rubric_version = :rv, updated_at = now() WHERE id = :id"),
            {"d": rb["difficulty"], "tp": rb["total_points"],
             "rv": RUBRIC_VERSION, "id": ex_id})

        # delete existing draft criteria for this rubric version and re-insert
        conn.execute(text(
            "DELETE FROM content.rubric_steps WHERE exercise_id = :e AND rubric_version = :rv"),
            {"e": ex_id, "rv": RUBRIC_VERSION})

        for c in rb["criteria"]:
            ikey = f"rubric:{rb['rubric_id']}:step:{c['step_number']}"
            conn.execute(text("""
                INSERT INTO content.rubric_steps
                    (exercise_id, rubric_version, step_number, description,
                     expected_result_latex, sympy_validation_rule, applicability,
                     allocated_points, source, scoring_guidance)
                VALUES (:e, :rv, :n, :d, :er, :sr, :app, :pts, 'AI_DRAFT', :sg)
            """), {
                "e": ex_id, "rv": RUBRIC_VERSION, "n": c["step_number"],
                "d": clean(c.get("description", ""))[:2000],
                "er": clean(c.get("expected_result_latex", ""))[:2000] or None,
                "sr": c.get("sympy_validation_rule") or None,
                "app": c.get("applicability", "NARRATIVE"),
                "pts": c["allocated_points"],
                "sg": clean(c.get("scoring_guidance", ""))[:1000],
            })
        reg.record_import(f"poc_rubric:{rb['rubric_id']}", "postgres", RUBRIC_VERSION,
                          f"poc_rubric:{rb['rubric_id']}")
        print(f"  OK {rb['rubric_id']} -> exercise_id={ex_id} ({len(rb['criteria'])} steps)")
        inserted += 1

reg.close()
print(f"\nInserted: {inserted} rubrics | Skipped: {skipped}")
