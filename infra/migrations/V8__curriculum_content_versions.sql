BEGIN;
ALTER TABLE curriculum.course_summaries ADD COLUMN version BIGINT NOT NULL DEFAULT 1;
CREATE TABLE content.exercise_verification_inputs (
    exercise_id BIGINT NOT NULL REFERENCES content.exercises(id),
    exercise_version BIGINT NOT NULL,
    inputs JSONB NOT NULL,
    PRIMARY KEY (exercise_id, exercise_version)
);
CREATE TABLE content.exercise_revision_snapshots (
    exercise_id BIGINT NOT NULL REFERENCES content.exercises(id),
    exercise_version BIGINT NOT NULL,
    snapshot JSONB NOT NULL,
    superseded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (exercise_id, exercise_version)
);
CREATE VIEW content.eligible_tc_exercises AS
SELECT e.id, e.public_id, e.title, e.version, e.difficulty, e.statement_latex,
       e.total_points, e.rubric_version
FROM content.exercises AS e
JOIN content.version_publication_decisions AS d
  ON d.exercise_id=e.id AND d.exercise_version=e.version AND d.outcome='PASS'
WHERE e.in_program AND e.publication_state='PUBLISHED'
  AND EXISTS (SELECT 1 FROM content.exercise_skills es WHERE es.exercise_id=e.id)
  AND NOT EXISTS (
    SELECT 1 FROM content.exercise_skills es JOIN curriculum.skills s ON s.id=es.skill_id
    WHERE es.exercise_id=e.id AND (
      NOT s.in_program OR NOT EXISTS (
        SELECT 1 FROM curriculum.chapter_skills cs JOIN curriculum.chapters c ON c.id=cs.chapter_id
        WHERE cs.skill_id=s.id AND c.target_track='TRONC_COMMUN_BIOF'
      )
    )
  );
COMMIT;
