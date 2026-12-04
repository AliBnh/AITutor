"""Validate stored versions against the reviewed Phase 0 curriculum catalogue."""
import json

from sqlalchemy import text

from export_curated_drafts import compile_drafts
from publication_transaction import _record_decision


def _stored_rubric(connection, exercise):
    rows = connection.execute(text("""
        SELECT step_number, allocated_points, source, applicability, scoring_guidance,
               sympy_validation_rule
          FROM content.rubric_steps
         WHERE exercise_id=:id AND rubric_version=:version
         ORDER BY step_number
    """), {"id": exercise["id"], "version": exercise["rubric_version"]}).mappings()
    return [{
        "step_number": row["step_number"],
        "allocated_points": row["allocated_points"],
        "source": row["source"],
        "applicability": row["applicability"],
        "scoring_guidance": row["scoring_guidance"],
        "typed_verification_rule": (json.loads(row["sympy_validation_rule"])
                                    if row["sympy_validation_rule"] else None),
    } for row in rows]


def publish_curated_library(connection):
    """Validate and enqueue reviewed exercises. The caller owns the transaction."""
    _, candidates = compile_drafts()
    decisions = {}
    for candidate in candidates:
        key = candidate["record_id"]
        row = connection.execute(text("""
            SELECT id, version, rubric_version, publication_state, in_program, needs_solution,
                   title, source_url, origin, statement_latex, solution_latex, total_points
              FROM content.exercises WHERE import_key=:key FOR UPDATE
        """), {"key": key}).mappings().one()
        skills = connection.execute(text("""
            SELECT s.code FROM content.exercise_skills AS es
              JOIN curriculum.skills AS s ON es.skill_id=s.id
              JOIN curriculum.chapter_skills AS cs ON s.id=cs.skill_id
              JOIN curriculum.chapters AS c ON cs.chapter_id=c.id
             WHERE es.exercise_id=:id AND s.in_program AND c.target_track='TRONC_COMMUN_BIOF'
               AND c.order_index=:chapter
        """), {"id": row["id"], "chapter": candidate["chapter_ids"][0]}).scalars().all()
        criteria = candidate["criteria"]
        fields = ("title", "source_url", "origin", "statement_latex", "solution_latex",
                  "total_points")
        rubric_keys = ("step_number", "allocated_points", "source", "applicability",
                       "scoring_guidance", "typed_verification_rule")
        expected_rubric = [{field: criterion.get(field) for field in rubric_keys}
                           for criterion in criteria]
        rubric_verified = bool(criteria) and all(
            criterion["applicability"] == "NARRATIVE" and criterion["scoring_guidance"]
            or criterion["applicability"] == "SYMBOLIC" and criterion["typed_verification_rule"]
            for criterion in expected_rubric
        )
        try:
            rubric_matches = _stored_rubric(connection, row) == expected_rubric
        except (TypeError, ValueError):
            rubric_matches = False
        passed = (
            row["in_program"] and not row["needs_solution"]
            and skills == candidate["skill_codes"]
            and all(row[field] == candidate[field] for field in fields)
            and bool(row["statement_latex"] and row["solution_latex"])
            and rubric_matches and rubric_verified
            and sum(criterion["allocated_points"] for criterion in criteria) == row["total_points"]
        )
        decisions[key] = _record_decision(
            connection, row, candidate, "PASS" if passed else "FAIL",
        )
    return decisions


def reviewed_courses(connection):
    """Return stored course versions whose body and curriculum link match the reviewed source."""
    from compile_curated import BASE, compile_catalog

    reviews = json.loads((BASE / "review_sources.json").read_text(encoding="utf-8"))
    catalog = {entry["chapter"]: entry for entry in compile_catalog()}
    rows = connection.execute(text("""
        SELECT c.order_index AS chapter, s.public_id, s.concept_summary_latex
          FROM curriculum.course_summaries AS s
          JOIN curriculum.course_summary_skills AS ss ON ss.summary_id=s.id
          JOIN curriculum.skills AS sk ON sk.id=ss.skill_id AND sk.in_program
          JOIN curriculum.chapter_skills AS cs ON cs.skill_id=sk.id
          JOIN curriculum.chapters AS c ON c.id=cs.chapter_id
         WHERE c.target_track='TRONC_COMMUN_BIOF'
           AND s.import_key='curated-course-' || lpad(c.order_index::text, 2, '0')
         ORDER BY c.order_index
    """)).mappings()
    return [dict(row) for row in rows
            if row["chapter"] in catalog
            and reviews.get(str(row["chapter"])) == catalog[row["chapter"]]["source_sha256"]
            and row["concept_summary_latex"] == catalog[row["chapter"]]["course"]]
