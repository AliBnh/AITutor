"""TC Sciences BIOF chapter, skill, summary and prerequisite APIs."""
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text

from common import configure, engine, identity, one, professor, rows
from graph import prerequisite_graph
from course_lessons import LESSONS

app = FastAPI(title="AITutor curriculum")
configure(app)
TRACK = "TRONC_COMMUN_BIOF"
CUR = "/api/v1/curriculum"
ADMIN = "/api/v1/admin"
SKILL_FIELDS = 's.public_id AS id, s.code, s.name, s.description, s.in_program AS "inProgram", s.version'
CHAPTER_FIELDS = 'public_id AS id,title,semester,order_index AS "orderIndex",version'
Required = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]


class Chapter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Required
    semester: Literal[1, 2]
    orderIndex: int = Field(gt=0, le=500)
    skillIds: list[UUID] = Field(min_length=1, max_length=100)


class SkillEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=0)
    name: Required | None = None
    description: str | None = Field(default=None, max_length=2000)
    inProgram: bool | None = None


class SummaryEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=0)
    conceptSummaryLatex: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=25000)]
    keyTheoremsLatex: str | None = Field(default=None, max_length=25000)
    workedExamplesLatex: str | None = Field(default=None, max_length=25000)


class Prerequisite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prerequisiteId: UUID
    version: int = Field(ge=0)


def skills(db, chapter, show_all):
    return rows(db, f"""SELECT {SKILL_FIELDS} FROM curriculum.skills s
        JOIN curriculum.chapter_skills cs ON cs.skill_id=s.id
        JOIN curriculum.chapters c ON c.id=cs.chapter_id
        WHERE c.public_id=:chapter AND c.target_track=:track
          AND (:show_all OR s.in_program) ORDER BY s.code""",
        chapter=chapter, track=TRACK, show_all=show_all)


def find_skill(db, skill, *, lock=False):
    suffix = " FOR UPDATE OF s" if lock else ""
    return one(db, f"""SELECT s.id AS internal_id, {SKILL_FIELDS} FROM curriculum.skills s
        WHERE s.public_id=:skill AND EXISTS (
            SELECT 1 FROM curriculum.chapter_skills cs JOIN curriculum.chapters c ON c.id=cs.chapter_id
            WHERE cs.skill_id=s.id AND c.target_track=:track
        ){suffix}""", skill=skill, track=TRACK)


@app.get(CUR + "/chapters", dependencies=[Depends(identity)])
def chapters():
    with engine().connect() as db:
        result = rows(db, f"SELECT {CHAPTER_FIELDS} FROM curriculum.chapters WHERE target_track=:track ORDER BY order_index", track=TRACK)
        for chapter in result:
            chapter["skills"] = skills(db, chapter["id"], False)
    return result


@app.get(CUR + "/chapters/{chapter}/skills", dependencies=[Depends(identity)])
def chapter_skills(chapter: UUID, filter: Literal["in_program_only", "all"] = "in_program_only"):
    with engine().connect() as db:
        one(db, "SELECT public_id FROM curriculum.chapters WHERE public_id=:chapter AND target_track=:track", chapter=chapter, track=TRACK)
        return skills(db, chapter, filter == "all")


@app.get(CUR + "/skills/{skill}/summary", dependencies=[Depends(identity)])
def course(skill: UUID):
    with engine().connect() as db:
        target = find_skill(db, skill)
        if not target["inProgram"]:
            raise HTTPException(404, "unavailable")
        summary = one(db, """SELECT cs.public_id AS id, cs.version,
            cs.concept_summary_latex AS "conceptSummaryLatex", cs.key_theorems_latex AS "keyTheoremsLatex",
            cs.worked_examples_latex AS "workedExamplesLatex", cs.last_updated_at AS "lastUpdatedAt"
            FROM curriculum.course_summaries cs JOIN curriculum.course_summary_skills link ON link.summary_id=cs.id
            WHERE link.skill_id=:skill""", skill=target["internal_id"])
        summary["lessonSections"] = [{"title": title, "body": body}
                                     for title, _, body in LESSONS.get(target["code"], ())]
        return summary


@app.get(CUR + "/skills/{skill}/prerequisites", dependencies=[Depends(identity)])
def graph(skill: UUID):
    with engine().connect() as db:
        root = find_skill(db, skill)
        if not root["inProgram"]:
            raise HTTPException(404, "unavailable")
        data = db.execute(text("""SELECT s.public_id, p.public_id FROM curriculum.skill_prerequisites e
            JOIN curriculum.skills s ON s.id=e.skill_id
            JOIN curriculum.skills p ON p.id=e.prerequisite_skill_id
            WHERE s.in_program AND p.in_program AND EXISTS (
                SELECT 1 FROM curriculum.chapter_skills cs JOIN curriculum.chapters c ON c.id=cs.chapter_id
                WHERE cs.skill_id=p.id AND c.target_track=:track
            )"""), {"track": TRACK})
        return prerequisite_graph(((str(source), str(target)) for source, target in data), str(skill))


@app.post(ADMIN + "/chapters", status_code=201, dependencies=[Depends(professor)])
def create_chapter(body: Chapter):
    with engine().begin() as db:
        ids = [find_skill(db, item)["internal_id"] for item in sorted(set(body.skillIds))]
        chapter = one(db, f"""INSERT INTO curriculum.chapters(title,semester,target_track,order_index)
            VALUES (:title,:semester,:track,:number) RETURNING id AS internal_id,{CHAPTER_FIELDS}""",
            title=body.title, semester=body.semester, track=TRACK, number=body.orderIndex)
        for skill in ids:
            db.execute(text("INSERT INTO curriculum.chapter_skills VALUES (:chapter,:skill)"),
                       {"chapter": chapter["internal_id"], "skill": skill})
        del chapter["internal_id"]
        return chapter


def check_version(row, expected):
    if row["version"] != expected:
        raise HTTPException(409, "revision_conflict")


@app.patch(ADMIN + "/skills/{skill}", dependencies=[Depends(professor)])
@app.put(ADMIN + "/skills/{skill}", dependencies=[Depends(professor)])
def edit_skill(skill: UUID, body: SkillEdit):
    with engine().begin() as db:
        current = find_skill(db, skill, lock=True)
        check_version(current, body.version)
        fields = {"name": body.name or current["name"],
                  "description": body.description if "description" in body.model_fields_set else current["description"],
                  "in_program": current["inProgram"] if body.inProgram is None else body.inProgram}
        db.execute(text("""UPDATE curriculum.skills SET name=:name,description=:description,
            in_program=:in_program,version=version+1 WHERE id=:id"""), {**fields, "id": current["internal_id"]})
        updated = find_skill(db, skill)
        del updated["internal_id"]
        return updated


@app.put(ADMIN + "/skills/{skill}/summary", dependencies=[Depends(professor)])
def edit_summary(skill: UUID, body: SummaryEdit):
    with engine().begin() as db:
        target = find_skill(db, skill, lock=True)
        params = {"skill": target["internal_id"], "concept": body.conceptSummaryLatex,
                  "theorems": body.keyTheoremsLatex, "examples": body.workedExamplesLatex}
        current = db.execute(text("""SELECT c.id,c.version FROM curriculum.course_summaries c
            JOIN curriculum.course_summary_skills link ON link.summary_id=c.id
            WHERE link.skill_id=:skill FOR UPDATE OF c"""), params).mappings().one_or_none()
        if current is None:
            if body.version != 0:
                raise HTTPException(409, "revision_conflict")
            result = one(db, """INSERT INTO curriculum.course_summaries
                (concept_summary_latex,key_theorems_latex,worked_examples_latex)
                VALUES (:concept,:theorems,:examples) RETURNING id AS internal_id,public_id AS id,version""", **params)
            db.execute(text("INSERT INTO curriculum.course_summary_skills VALUES (:summary,:skill)"),
                       {**params, "summary": result.pop("internal_id")})
        else:
            check_version(current, body.version)
            result = one(db, """UPDATE curriculum.course_summaries SET concept_summary_latex=:concept,
                key_theorems_latex=:theorems,worked_examples_latex=:examples,last_updated_at=now(),
                version=version+1 WHERE id=:id RETURNING public_id AS id,version""", **params, id=current["id"])
        return result


def change_edge(skill, prerequisite, version, remove):
    if skill == prerequisite:
        raise HTTPException(422, "self_prerequisite")
    with engine().begin() as db:
        locked = {key: find_skill(db, key, lock=True) for key in sorted((skill, prerequisite))}
        current = locked[skill]
        check_version(current, version)
        params = {"skill": current["internal_id"], "prerequisite": locked[prerequisite]["internal_id"]}
        sql = ("DELETE FROM curriculum.skill_prerequisites WHERE skill_id=:skill AND prerequisite_skill_id=:prerequisite"
               if remove else "INSERT INTO curriculum.skill_prerequisites VALUES (:skill,:prerequisite) ON CONFLICT DO NOTHING")
        if db.execute(text(sql), params).rowcount:
            db.execute(text("UPDATE curriculum.skills SET version=version+1 WHERE id=:skill"), params)
        return {"version": find_skill(db, skill)["version"]}


@app.post(ADMIN + "/skills/{skill}/prerequisites", dependencies=[Depends(professor)])
def add_prerequisite(skill: UUID, body: Prerequisite):
    return change_edge(skill, body.prerequisiteId, body.version, False)


@app.delete(ADMIN + "/skills/{skill}/prerequisites/{prerequisite}", dependencies=[Depends(professor)])
def remove_prerequisite(skill: UUID, prerequisite: UUID, version: Annotated[int, Query(ge=0)]):
    return change_edge(skill, prerequisite, version, True)
