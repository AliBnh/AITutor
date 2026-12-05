"""Transactional intake, revision handling and feedback projections."""
import json

from fastapi import HTTPException
from sqlalchemy import text

from common import one, rows


def lock_attempt(db, attempt):
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:attempt AS text), 0))"),
               {"attempt": attempt})


def enqueue(db, submission, revision):
    db.execute(text("""INSERT INTO progress.outbox_events(event_id,event_type,aggregate_id,payload)
        VALUES (gen_random_uuid(),'submission.created',CAST(:id AS text),
            jsonb_build_object('submissionId',CAST(:id AS text),'revision',CAST(:revision AS integer)))"""),
        {"id": submission, "revision": revision})


def accept_for_grading(db, attempt, row_id):
    db.execute(text("""UPDATE progress.submissions SET grading_requested_at=now() WHERE id=:id"""), {"id": row_id})
    db.execute(text("""INSERT INTO progress.student_skill_progress
        (student_user_id,skill_id,attempts_count,last_practiced_at)
        SELECT s.student_user_id,ss.skill_id,1,now() FROM progress.submissions s
        JOIN progress.submission_skills ss ON ss.submission_id=s.id WHERE s.id=:id
        ON CONFLICT (student_user_id,skill_id) DO UPDATE
        SET attempts_count=progress.student_skill_progress.attempts_count+1,last_practiced_at=now()"""), {"id": row_id})
    enqueue(db, attempt, 1)


def own_submission(db, attempt, student):
    return one(db, """SELECT s.id,s.revision,s.status FROM progress.submissions s
        JOIN users.users u ON u.id=s.student_user_id WHERE s.public_id=:attempt AND u.public_id=:student""",
        attempt=attempt, student=student)


def feedback_view(db, attempt, student):
    submission = own_submission(db, attempt, student)
    result = {"submissionId": attempt, "revision": submission["revision"], "status": submission["status"]}
    if submission["status"] not in ("GRADED", "FLAGGED"):
        return result
    report = one(db, """SELECT id,total_score AS "totalScore",max_possible_score AS "maxPossibleScore",
        sympy_verified AS "sympyVerified",uncertainty_reasons AS "uncertaintyReasons"
        FROM grading.grading_feedback WHERE submission_id=:id AND revision=:revision""",
        id=submission["id"], revision=submission["revision"])
    result["criteria"] = rows(db, """SELECT r.step_number AS "stepNumber",r.allocated_points AS "allocatedPoints",
        COALESCE(r.scoring_guidance,r.description) AS guidance,e.obtained_score AS "obtainedScore",
        e.verification_outcome AS "verificationOutcome",e.evidence_lines AS "evidenceLines",
        e.pedagogical_explanation_latex AS "explanationLatex"
        FROM grading.step_evaluations e JOIN content.rubric_steps r ON r.id=e.rubric_step_id
        WHERE e.feedback_id=:id ORDER BY r.step_number""", id=report.pop("id"))
    result["steps"] = rows(db, """SELECT line_number AS "lineNumber",working_latex AS "workingLatex"
        FROM progress.submission_steps WHERE submission_id=:id AND revision=:revision ORDER BY line_number""",
        id=submission["id"], revision=submission["revision"])
    return {**result, **report}


def clarify(db, attempt, student, request):
    lock_attempt(db, attempt)
    current = own_submission(db, attempt, student)
    prior = rows(db, """SELECT base_revision FROM progress.clarification_requests
        WHERE submission_id=:id AND request_id=:request""", id=current["id"], request=request.requestId)
    lines = [item.model_dump() for item in request.steps]
    if prior:
        revision = prior[0]["base_revision"] + 1
        saved = rows(db, """SELECT line_number AS "lineNumber",working_latex AS "workingLatex"
            FROM progress.submission_steps WHERE submission_id=:id AND revision=:revision ORDER BY line_number""",
            id=current["id"], revision=revision)
        if prior[0]["base_revision"] != request.expectedRevision or saved != lines:
            raise HTTPException(409, "idempotency_conflict")
        return {"submissionId": attempt, "revision": revision}
    if current["status"] != "FLAGGED" or current["revision"] != request.expectedRevision:
        raise HTTPException(409, "revision_conflict")
    revision = current["revision"] + 1
    db.execute(text("""INSERT INTO progress.clarification_requests
        VALUES (:id,:request,:base)"""), {"id": current["id"], "request": request.requestId, "base": current["revision"]})
    db.execute(text("""INSERT INTO progress.submission_steps
        (submission_id,line_number,working_latex,revision,is_clarified)
        VALUES (:id,:lineNumber,:workingLatex,:revision,true)"""),
        [{"id": current["id"], "revision": revision, **line} for line in lines])
    db.execute(text("""UPDATE progress.submissions SET revision=:revision,status='SUBMITTED',
        grading_requested_at=now(),updated_at=now() WHERE id=:id"""), {"id": current["id"], "revision": revision})
    enqueue(db, attempt, revision)
    return {"submissionId": attempt, "revision": revision}


def store_grade(db, submission, criteria):
    status = "FLAGGED" if any(c["outcome"] == "INCONCLUSIVE" for c in criteria) else "GRADED"
    total = sum(c["score"] for c in criteria)
    maximum = sum(c["allocated_points"] for c in criteria)
    verified = status == "GRADED" and all(c["sympy_verified"] for c in criteria)
    row = one(db, """INSERT INTO grading.grading_feedback
        (submission_id,revision,total_score,max_possible_score,sympy_verified,status,uncertainty_reasons)
        VALUES (:id,:revision,:total,:maximum,:verified,:status,:reason) RETURNING id""",
        id=submission["id"], revision=submission["revision"],
        total=total, maximum=maximum, verified=verified, status=status,
        reason="Certains critères demandent une justification supplémentaire." if status == "FLAGGED" else None)
    db.execute(text("""INSERT INTO grading.step_evaluations
        (feedback_id,rubric_step_id,obtained_score,verification_outcome,error_category,evidence_lines,
         pedagogical_explanation_latex,justification)
        VALUES (:feedback,:id,:score,:outcome,:category,:lines,:explanation,:explanation)"""),
        [dict(item, feedback=row["id"]) for item in criteria])
    db.execute(text("""UPDATE progress.submissions SET status=:status,updated_at=now() WHERE id=:id"""),
               {"id": submission["id"], "status": status})
    if status == "GRADED":
        enqueue_final(db, submission, total, maximum, verified)


def enqueue_final(db, submission, total, maximum, verified):
    payload = json.dumps({"submissionId": str(submission["public_id"]), "revision": submission["revision"],
                              "totalScore": str(total), "maxPossibleScore": str(maximum),
                              "rubricVersion": submission["rubric_version"], "exerciseVersion": submission["exercise_version"],
                              "sympyVerified": verified})
    db.execute(text("""INSERT INTO grading.outbox_events(event_id,event_type,aggregate_id,payload)
            VALUES (gen_random_uuid(),'grading.completed',CAST(:id AS text),CAST(:payload AS jsonb))"""),
            {"id": submission["public_id"], "payload": payload})


def professor_review(db, attempt, actor, request):
    lock_attempt(db, attempt)
    submission = one(db, """SELECT id,public_id,revision,status,rubric_version,exercise_version
        FROM progress.submissions WHERE public_id=:attempt""", attempt=attempt)
    if submission["status"] != "FLAGGED" or submission["revision"] != request.expectedRevision:
        raise HTTPException(409, "revision_conflict")
    report = one(db, """SELECT id,max_possible_score FROM grading.grading_feedback WHERE
        submission_id=:id AND revision=:revision""", **submission)
    parts = rows(db, """SELECT e.id,e.verification_outcome,r.step_number,r.allocated_points
        FROM grading.step_evaluations e JOIN content.rubric_steps r ON r.id=e.rubric_step_id
        WHERE feedback_id=:id""", id=report["id"])
    unresolved = {p["step_number"]: p for p in parts if p["verification_outcome"] == "INCONCLUSIVE"}
    marks = {mark.stepNumber: mark for mark in request.marks}
    if not unresolved or set(marks) != set(unresolved) or len(marks) != len(request.marks):
        raise HTTPException(422, "unresolved_criteria_required")
    present = {line["line_number"] for line in rows(db, """SELECT line_number FROM progress.submission_steps
        WHERE submission_id=:id AND revision=:revision""", **submission)}
    for step, mark in marks.items():
        if (mark.score > unresolved[step]["allocated_points"] or not set(mark.evidenceLines) <= present
                or (mark.score > 0 and not mark.evidenceLines)):
            raise HTTPException(422, "invalid_review_evidence")
        db.execute(text("""UPDATE grading.step_evaluations SET obtained_score=:score,
            verification_outcome='NOT_APPLICABLE',evidence_lines=:lines,
            pedagogical_explanation_latex=:reason,justification=:reason WHERE id=:id"""),
            {"id": unresolved[step]["id"], "score": mark.score, "lines": mark.evidenceLines, "reason": mark.justification})
    total = one(db, "SELECT sum(obtained_score) AS total FROM grading.step_evaluations WHERE feedback_id=:id",
                id=report["id"])["total"]
    db.execute(text("""UPDATE grading.grading_feedback SET status='GRADED',total_score=:total,
        sympy_verified=false,uncertainty_reasons=NULL WHERE id=:id"""), {"total": total, "id": report["id"]})
    db.execute(text("UPDATE progress.submissions SET status='GRADED',updated_at=now() WHERE id=:id"), submission)
    db.execute(text("""INSERT INTO grading.professor_reviews(submission_id,revision,professor_user_id,marks)
        SELECT :id,:revision,u.id,CAST(:marks AS jsonb) FROM users.users u WHERE u.public_id=:actor"""),
        {**submission, "marks": request.model_dump_json(), "actor": actor})
    enqueue_final(db, submission, total, report["max_possible_score"], False)
    return {"submissionId": attempt, "revision": submission["revision"], "status": "GRADED"}
