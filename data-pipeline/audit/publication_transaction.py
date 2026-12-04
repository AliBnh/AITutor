"""Validated publication transaction for the narrow Phase 0 quadratic workflow."""
from dataclasses import asdict
import hashlib
import json

from sqlalchemy import text

from polynomial_publication_probe import passes_checks
from polynomial_verifier import rational


def commit_quadratic_decision(connection, candidate):
    """Apply an immutable decision to the matching locked draft.

    Caller owns the transaction. This accepts only the validated quadratic
    method exercised by Phase 0, and does not accept a caller-supplied verdict.
    """
    points = tuple((str(rational(x)), str(rational(y))) for x, y in candidate.points)
    conditions = " et ".join(f"P({x})={y}" for x, y in points)
    canonical = f"Déterminer P de degré 2 tel que {conditions}."
    if candidate.statement != canonical:
        raise ValueError("Statement does not encode the verified constraints")
    row = connection.execute(text("""
        SELECT id, version, statement_latex, solution_latex, total_points,
               in_program, publication_state, source_url, rubric_version
          FROM content.exercises WHERE public_id = :public_id FOR UPDATE
    """), {"public_id": candidate.exercise_id}).mappings().one_or_none()
    if row is None or row["version"] != candidate.version:
        raise ValueError("Unknown or stale version")
    expected_solution = json.dumps(candidate.coefficients, ensure_ascii=False)
    if (row["statement_latex"] != candidate.statement
            or row["solution_latex"] != expected_solution
            or row["total_points"] != candidate.total_points
            or row["source_url"] != candidate.source_locator):
        raise ValueError("Verification evidence does not match the stored version")
    rubric = connection.execute(text("""
        SELECT scoring_guidance, allocated_points FROM content.rubric_steps
         WHERE exercise_id=:id AND rubric_version=:rubric ORDER BY step_number
    """), {"id": row["id"], "rubric": row["rubric_version"]}).all()
    if [tuple(step) for step in rubric] != list(candidate.rubric):
        raise ValueError("Verification evidence does not match the stored rubric")
    outcome = "PASS" if row["in_program"] and passes_checks(candidate) else "FAIL"
    return _record_decision(connection, row, asdict(candidate), outcome)


def _record_decision(connection, row, evidence, outcome):
    """Record verified evidence while the caller holds the parent exercise lock."""
    digest = hashlib.sha256(json.dumps(
        evidence, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")).hexdigest()
    params = {"id": row["id"], "version": row["version"], "digest": digest, "outcome": outcome}
    prior = connection.execute(text("""
        SELECT evidence_sha256, outcome FROM content.version_publication_decisions
        WHERE exercise_id=:id AND exercise_version=:version
    """), params).one_or_none()
    if prior is not None:
        if tuple(prior) != (digest, outcome):
            raise ValueError("Content or verification changed for an existing version")
        return outcome
    if row["publication_state"] not in {"DRAFT", "PENDING_VALIDATION"}:
        raise ValueError("Only a draft can receive an initial decision")

    connection.execute(text("""
        INSERT INTO content.version_publication_decisions
            (exercise_id, exercise_version, evidence_sha256, outcome)
        VALUES (:id, :version, :digest, :outcome)
    """), params)
    if outcome == "PASS":
        connection.execute(text("""
            UPDATE content.exercises
               SET publication_state='PUBLISHED', needs_review=FALSE, updated_at=now()
             WHERE id=:id AND version=:version
        """), params)
        connection.execute(text("""
            INSERT INTO content.publication_outbox (exercise_id, exercise_version, action)
            VALUES (:id, :version, 'UPSERT')
        """), params)
    return outcome


def withdraw(connection, exercise_id, version):
    params = {"id": exercise_id, "version": version}
    count = connection.execute(text("""
        UPDATE content.exercises SET publication_state='WITHDRAWN', updated_at=now()
         WHERE id=:id AND version=:version AND publication_state='PUBLISHED'
    """), params).rowcount
    if count:
        connection.execute(text("""
            INSERT INTO content.publication_outbox (exercise_id, exercise_version, action)
            VALUES (:id, :version, 'REMOVE') ON CONFLICT DO NOTHING
        """), params)
    return bool(count)
