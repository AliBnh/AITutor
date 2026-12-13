"""Eligible exercise reads and transactionally versioned Professor writes."""
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text

import pipeline  # noqa: F401
from common import configure, engine, identity, one, professor, rows
from polynomial_verifier import rational, verify_quadratic
from publication_transaction import _record_decision, withdraw
from public_rubrics import rubric_labels

app = FastAPI(title="AITutor content")
configure(app)
PUBLIC = "/api/v1/content/exercises"
ADMIN = "/api/v1/admin/exercises"
PROJECTION = 'e.public_id AS id,e.title,e.version,e.difficulty,e.statement_latex AS "statementLatex"'
QUADRATIC_GUIDANCE = (
    "Écrire P(x)=ax²+bx+c et identifier le terme constant.",
    "Utiliser les autres observations pour déterminer a et b.",
    "Vérifier les trois observations et que a est non nul.",
)
DIFFICULTY = Literal["FOUNDATIONAL", "INTERMEDIATE", "ADVANCED", "EXAM_CHALLENGE"]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]
Number = Annotated[str, StringConstraints(min_length=1, max_length=40)]


class Criterion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    points: Decimal = Field(gt=0, max_digits=6, decimal_places=2)
    guidance: Short
    expectedResultLatex: Short | None = None


class Quadratic(BaseModel):
    model_config = ConfigDict(extra="forbid")
    observations: tuple[tuple[Number, Number], tuple[Number, Number], tuple[Number, Number]]
    coefficients: tuple[Number, Number, Number]


class Exercise(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(default=0, ge=0)
    title: Short
    statementLatex: Long
    solutionLatex: Long
    difficulty: DIFFICULTY
    skills: list[Short] = Field(min_length=1, max_length=15)
    totalPoints: Decimal = Field(gt=0, max_digits=6, decimal_places=2)
    criteria: list[Criterion] = Field(min_length=1, max_length=25)
    quadratic: Quadratic | None = None


class RubricEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    totalPoints: Decimal = Field(gt=0, max_digits=6, decimal_places=2)
    criteria: list[Criterion] = Field(min_length=1, max_length=25)


class StepEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    criterion: Criterion


def eligible(db, exercise):
    return one(db, f"""SELECT e.id AS internal_id, {PROJECTION}, e.total_points, e.rubric_version, original.import_key
        FROM content.eligible_tc_exercises e
        JOIN content.exercises original ON original.id=e.id
        WHERE e.public_id=:exercise""", exercise=exercise)


@app.get(PUBLIC, dependencies=[Depends(identity)])
def list_exercises(skill: str | None = Query(default=None, max_length=50), difficulty: DIFFICULTY | None = None,
                   limit: int = Query(default=20, ge=1, le=100), offset: int = Query(default=0, ge=0, le=10000)):
    with engine().connect() as db:
        items = rows(db, f"""SELECT {PROJECTION}
            FROM content.eligible_tc_exercises e WHERE
            (CAST(:difficulty AS text) IS NULL OR e.difficulty=:difficulty)
            AND (CAST(:skill AS text) IS NULL OR EXISTS (
                SELECT 1 FROM content.exercise_skills es JOIN curriculum.skills s ON s.id=es.skill_id
                WHERE es.exercise_id=e.id AND s.code=:skill
            )) ORDER BY e.title,e.public_id LIMIT :count OFFSET :offset""",
            difficulty=difficulty, skill=skill, count=limit + 1, offset=offset)
        return {"items": items[:limit], "offset": offset, "limit": limit, "hasMore": len(items) > limit}


@app.get(PUBLIC + "/{exercise}", dependencies=[Depends(identity)])
def detail(exercise: UUID):
    with engine().connect() as db:
        row = eligible(db, exercise)
        return {key: row[key] for key in ("id", "title", "statementLatex", "difficulty", "version")}


@app.get(PUBLIC + "/{exercise}/rubric", dependencies=[Depends(identity)])
def rubric(exercise: UUID):
    with engine().connect() as db:
        row = eligible(db, exercise)
        result = rows(db, """SELECT step_number AS "stepNumber", allocated_points AS "allocatedPoints"
            FROM content.rubric_steps WHERE exercise_id=:id AND rubric_version=:version
            ORDER BY step_number""", id=row["internal_id"], version=row["rubric_version"])
        steps = [dict(step, description=label) for step, label in zip(result, rubric_labels(row, result), strict=True)]
        return {"version": row["rubric_version"], "totalPoints": row["total_points"], "steps": steps}


def locked(db, exercise):
    return one(db, """SELECT id,public_id,version,publication_state,rubric_version,
        title,statement_latex,solution_latex,difficulty,total_points,origin
        FROM content.exercises WHERE public_id=:exercise FOR UPDATE""", exercise=exercise)


def skill_ids(db, codes):
    result = db.execute(text("""SELECT s.id FROM curriculum.skills s WHERE s.code=ANY(:codes)
        AND s.in_program AND EXISTS(SELECT 1 FROM curriculum.chapter_skills cs JOIN curriculum.chapters c
        ON c.id=cs.chapter_id WHERE cs.skill_id=s.id AND c.target_track='TRONC_COMMUN_BIOF')
        ORDER BY s.id FOR SHARE OF s"""), {"codes": sorted(set(codes))}).scalars().all()
    if len(result) != len(set(codes)):
        raise HTTPException(422, "invalid_curriculum_scope")
    return result


def math_outcome(body):
    if sum(step.points for step in body.criteria) != body.totalPoints:
        return "FAIL"
    if body.quadratic is None:
        return "INCONCLUSIVE"
    if not set(body.skills) <= {"CH7_POLYNOMIALS", "CH8_EQUATIONS"}:
        return "FAIL"
    try:
        observations = [(str(rational(x)), str(rational(y))) for x, y in body.quadratic.observations]
        coefficients = [str(rational(term)) for term in body.quadratic.coefficients]
        given = " et ".join(f"P({x})={y}" for x, y in observations)
        if body.statementLatex != f"Déterminer P de degré 2 tel que {given}.":
            return "INCONCLUSIVE"
        a, b, c = coefficients
        worked = (f"Poser P(x)=ax²+bx+c. Résoudre le système obtenu avec les trois observations. "
                  f"On trouve a={a}, b={b}, c={c}. Vérifier ces coefficients dans les trois équations.")
        if body.solutionLatex != worked:
            return "INCONCLUSIVE"
        if tuple(step.guidance for step in body.criteria) != QUADRATIC_GUIDANCE or any(
                step.expectedResultLatex is not None for step in body.criteria):
            return "INCONCLUSIVE"
        return "PASS" if verify_quadratic(observations, coefficients) else "FAIL"
    except (ValueError, TypeError):
        return "FAIL"


def write_exercise(db, actor, body, exercise=None):
    skills = skill_ids(db, body.skills)
    outcome = math_outcome(body)
    params = {"title": body.title, "statement": body.statementLatex, "solution": body.solutionLatex,
              "difficulty": body.difficulty, "total": body.totalPoints, "actor": actor["id"]}
    if exercise is None:
        if body.version != 0:
            raise HTTPException(409, "revision_conflict")
        row = one(db, """INSERT INTO content.exercises
            (import_key,title,statement_latex,solution_latex,difficulty,origin,author_user_id,total_points,rubric_version)
            VALUES (:key,:title,:statement,:solution,:difficulty,'PROFESSOR_CREATED',
                (SELECT id FROM users.users WHERE public_id=:actor),:total,'phase2-v1')
            RETURNING id,public_id,version,publication_state,rubric_version""", **params, key="professor-" + uuid4().hex)
    else:
        previous = locked(db, exercise)
        if previous["version"] != body.version:
            raise HTTPException(409, "revision_conflict")
        db.execute(text("""INSERT INTO content.exercise_revision_snapshots(exercise_id,exercise_version,snapshot)
            SELECT id,version,to_jsonb(e) || jsonb_build_object('skill_ids',
                (SELECT jsonb_agg(skill_id) FROM content.exercise_skills es WHERE es.exercise_id=e.id))
            FROM content.exercises e WHERE id=:id"""), {"id": previous["id"]})
        withdraw(db, previous["id"], previous["version"])
        row = one(db, """UPDATE content.exercises SET title=:title,statement_latex=:statement,
            solution_latex=:solution,difficulty=:difficulty,total_points=:total,
            version=version+1,rubric_version='phase2-v' || (version+1),
            publication_state='DRAFT',needs_review=true,needs_solution=false,updated_at=now()
            WHERE id=:key RETURNING id,public_id,version,publication_state,rubric_version""",
            **params, key=previous["id"])
        db.execute(text("DELETE FROM content.exercise_skills WHERE exercise_id=:id"), {"id": row["id"]})
    db.execute(text("INSERT INTO content.exercise_skills VALUES (:exercise,:skill)"),
               [{"exercise": row["id"], "skill": skill} for skill in skills])
    db.execute(text("""INSERT INTO content.rubric_steps
        (exercise_id,rubric_version,step_number,expected_result_latex,allocated_points,
         source,scoring_guidance,applicability) VALUES
        (:id,:version,:step,:expected,:points,'PROFESSOR',:guidance,'NARRATIVE')"""),
        [{"id": row["id"], "version": row["rubric_version"], "step": i, "expected": item.expectedResultLatex,
          "points": item.points, "guidance": item.guidance} for i, item in enumerate(body.criteria, 1)])
    _record_decision(db, row, body.model_dump(mode="json"), outcome)
    if body.quadratic is not None:
        db.execute(text("""INSERT INTO content.exercise_verification_inputs VALUES
            (:id,:version,CAST(:inputs AS jsonb))"""),
            {"id": row["id"], "version": row["version"], "inputs": body.quadratic.model_dump_json()})
    return {"id": row["public_id"], "version": row["version"], "validation": outcome,
            "publicationState": "PUBLISHED" if outcome == "PASS" else "DRAFT"}


@app.post(ADMIN, status_code=201)
def create_exercise(body: Exercise, actor=Depends(professor)):
    with engine().begin() as db:
        return write_exercise(db, actor, body)


@app.put(ADMIN + "/{exercise}")
def edit_exercise(exercise: UUID, body: Exercise, actor=Depends(professor)):
    with engine().begin() as db:
        return write_exercise(db, actor, body, exercise)


def rubric_draft(db, exercise, version):
    current = locked(db, exercise)
    if current["version"] != version:
        raise HTTPException(409, "revision_conflict")
    args = {"id": current["id"], "version": version}
    verification = db.execute(text("""SELECT inputs FROM content.exercise_verification_inputs
        WHERE exercise_id=:id AND exercise_version=:version"""), args).scalar_one_or_none()
    skills = db.execute(text("""SELECT s.code FROM content.exercise_skills es
        JOIN curriculum.skills s ON s.id=es.skill_id WHERE es.exercise_id=:id ORDER BY s.code"""), args).scalars().all()
    criteria = rows(db, """SELECT allocated_points AS points, scoring_guidance AS guidance,
        expected_result_latex AS "expectedResultLatex" FROM content.rubric_steps
        WHERE exercise_id=:id AND rubric_version=:rubric ORDER BY step_number""",
        id=current["id"], rubric=current["rubric_version"])
    return {"version": version, "title": current["title"], "statementLatex": current["statement_latex"],
            "solutionLatex": current["solution_latex"], "difficulty": current["difficulty"],
            "skills": skills, "totalPoints": current["total_points"], "criteria": criteria,
            "quadratic": verification}


@app.post(ADMIN + "/{exercise}/rubric")
def replace_rubric(exercise: UUID, body: RubricEdit, actor=Depends(professor)):
    with engine().begin() as db:
        draft = rubric_draft(db, exercise, body.version)
        draft.update(totalPoints=body.totalPoints, criteria=body.criteria)
        return write_exercise(db, actor, Exercise.model_validate(draft), exercise)


@app.put(ADMIN + "/{exercise}/rubric/steps/{step_number}")
def replace_step(exercise: UUID, step_number: int, body: StepEdit, actor=Depends(professor)):
    with engine().begin() as db:
        draft = rubric_draft(db, exercise, body.version)
        if not 1 <= step_number <= len(draft["criteria"]):
            raise HTTPException(404, "unavailable")
        draft["criteria"][step_number - 1] = body.criterion
        return write_exercise(db, actor, Exercise.model_validate(draft), exercise)


@app.delete(ADMIN + "/{exercise}", status_code=204, dependencies=[Depends(professor)])
def withdraw_exercise(exercise: UUID, version: int = Query(ge=1)):
    with engine().begin() as db:
        row = locked(db, exercise)
        if row["version"] != version:
            raise HTTPException(409, "revision_conflict")
        withdraw(db, row["id"], version)
