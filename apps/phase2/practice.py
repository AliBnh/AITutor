"""Authenticated practice workspace and durable submission intake."""
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import text

from common import configure, engine, identity, one, rows
from tutor import mount_hints

app = FastAPI(title="AITutor practice")
configure(app)


class WorkingLine(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    lineNumber: int = Field(strict=True, ge=1, le=30)
    workingLatex: str = Field(min_length=1, max_length=1000)


class Attempt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    attemptId: UUID
    exerciseId: UUID
    exerciseVersion: int = Field(strict=True, ge=1)
    steps: list[WorkingLine] = Field(max_length=30)

    @model_validator(mode="after")
    def ordered(self):
        if [line.lineNumber for line in self.steps] != list(range(1, len(self.steps) + 1)):
            raise ValueError("working lines must be consecutively ordered")
        return self


def student(actor=Depends(identity)):
    if "STUDENT" not in actor["roles"]:
        raise HTTPException(403, "role_denied")
    return actor


def finish(body, actor, status):
    with engine().begin() as db:
        params = {"attempt": body.attemptId, "student": actor["id"], "exercise": body.exerciseId}
        # Serialize terminal actions for this attempt, including when no submission exists yet.
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:attempt AS text), 0))"), params)
        previous = rows(db, """SELECT s.id,s.revision,s.status,s.exercise_version,
            e.public_id AS exercise,u.public_id AS student
            FROM progress.submissions s JOIN content.exercises e ON e.id=s.exercise_id
            JOIN users.users u ON u.id=s.student_user_id WHERE s.public_id=:attempt""", **params)
        supplied = [line.model_dump() for line in body.steps]
        if previous:
            saved = previous[0]
            if saved["student"] != actor["id"]:
                raise HTTPException(404, "unavailable")
            steps = rows(db, """SELECT line_number AS "lineNumber",working_latex AS "workingLatex"
                FROM progress.submission_steps WHERE submission_id=:id AND revision=1
                ORDER BY line_number""", id=saved["id"])
            same_action = (saved["status"] == "SURRENDERED") == (status == "SURRENDERED")
            if not same_action or saved["exercise"] != body.exerciseId or (
                saved["exercise_version"] != body.exerciseVersion or steps != supplied
            ):
                raise HTTPException(409, "attempt_already_finished")
        else:
            exercise = one(db, """SELECT id,version FROM content.exercises
                WHERE public_id=:exercise FOR UPDATE""", **params)
            eligible = one(db, """SELECT id,rubric_version FROM content.eligible_tc_exercises
                WHERE public_id=:exercise""", **params)
            if exercise["version"] != body.exerciseVersion:
                raise HTTPException(409, "exercise_version_changed")
            saved = one(db, """INSERT INTO progress.submissions
                (public_id,student_user_id,exercise_id,exercise_version,rubric_version,status)
                SELECT :attempt,u.id,:id,:version,:rubric,:status FROM users.users u
                WHERE u.public_id=:student RETURNING id,revision,status""", **params,
                id=eligible["id"], version=exercise["version"], rubric=eligible["rubric_version"], status=status)
            if supplied:
                db.execute(text("""INSERT INTO progress.submission_steps(submission_id,line_number,working_latex)
                    VALUES (:id,:lineNumber,:workingLatex)"""), [{"id": saved["id"], **line} for line in supplied])
            db.execute(text("""INSERT INTO progress.submission_skills(submission_id,skill_id)
                SELECT :id,skill_id FROM content.exercise_skills WHERE exercise_id=:exercise"""),
                {"id": saved["id"], "exercise": eligible["id"]})
        return {"submissionId": body.attemptId, "revision": saved["revision"], "status": saved["status"]}


@app.post("/api/v1/submissions", status_code=202)
def submit(body: Attempt, actor=Depends(student)):
    if not body.steps:
        raise HTTPException(422, "working_required")
    return finish(body, actor, "SUBMITTED")


@app.post("/api/v1/submissions/surrender")
def surrender(body: Attempt, actor=Depends(student)):
    return finish(body, actor, "SURRENDERED")


@app.get("/api/v1/submissions/{attempt}/solution")
def solution(attempt: UUID, actor=Depends(student)):
    with engine().connect() as db:
        return one(db, """SELECT CASE WHEN e.version=s.exercise_version THEN e.solution_latex
            ELSE snapshot.snapshot->>'solution_latex' END AS "solutionLatex"
            FROM progress.submissions s JOIN users.users u ON u.id=s.student_user_id
            JOIN content.exercises e ON e.id=s.exercise_id
            LEFT JOIN content.exercise_revision_snapshots snapshot
              ON snapshot.exercise_id=e.id AND snapshot.exercise_version=s.exercise_version
            WHERE s.public_id=:attempt AND u.public_id=:student
            AND EXISTS (SELECT 1 FROM content.eligible_tc_exercises eligible WHERE eligible.id=e.id)""",
            attempt=attempt, student=actor["id"])


mount_hints(app, student)
