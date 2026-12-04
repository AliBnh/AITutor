-- V1__initial_schema.sql — AITutor domain schema (Phase 1)
-- Five service-owned schemas per HANDOFF.md: each service writes only its own.
-- FK order per workflow §0.6: chapters -> skills -> prerequisites ->
-- summaries -> exercises -> junctions -> rubric_steps -> hints.
-- Provenance, publication gating, idempotent finalization and
-- exercise versioning per HANDOFF.md contracts.

BEGIN;

-- =====================================================================
-- Schema: users (owner: user-service)
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS users;

CREATE TABLE users.users (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id       UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    email           VARCHAR(255) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    first_name      VARCHAR(100),
    last_name       VARCHAR(100),
    role            VARCHAR(20) NOT NULL CHECK (role IN ('STUDENT','PROFESSOR','ADMIN')),
    suspended       BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- No role discriminator table in Phase 1: specialization attributes
-- live in profile tables below (LSP-safe: one users row per person).

CREATE TABLE users.student_profiles (
    user_id             BIGINT PRIMARY KEY REFERENCES users.users(id) ON DELETE CASCADE,
    target_track        VARCHAR(50) NOT NULL DEFAULT 'TRONC_COMMUN_BIOF',
    enrollment_date     DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE users.professor_profiles (
    user_id             BIGINT PRIMARY KEY REFERENCES users.users(id) ON DELETE CASCADE,
    academic_specialty  VARCHAR(255),
    institution_name    VARCHAR(255)
);

-- Suspension history (HANDOFF: optional, audited, records responsible Admin)
CREATE TABLE users.suspension_actions (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    target_user_id  BIGINT NOT NULL REFERENCES users.users(id),
    admin_user_id   BIGINT NOT NULL REFERENCES users.users(id),
    action          VARCHAR(20) NOT NULL CHECK (action IN ('SUSPEND','UNSUSPEND')),
    reason          TEXT NOT NULL,
    occurred_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_suspension_target ON users.suspension_actions(target_user_id);

-- =====================================================================
-- Schema: curriculum (owner: curriculum-service)
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS curriculum;

CREATE TABLE curriculum.chapters (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id       UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    title           VARCHAR(255) NOT NULL,
    semester        SMALLINT NOT NULL CHECK (semester IN (1,2)),
    target_track    VARCHAR(50) NOT NULL DEFAULT 'TRONC_COMMUN_BIOF',
    order_index     INT NOT NULL UNIQUE,   -- 1..15 for TC BIOF
    version         BIGINT NOT NULL DEFAULT 0,  -- optimistic locking
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE curriculum.skills (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id       UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    code            VARCHAR(100) NOT NULL UNIQUE,   -- e.g. CH7_POLYNOMIALS
    name            VARCHAR(255) NOT NULL,
    in_program      BOOLEAN NOT NULL DEFAULT TRUE,
    description     TEXT,
    version         BIGINT NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Chapter-Skill: 1..* both ends (junction)
CREATE TABLE curriculum.chapter_skills (
    chapter_id      BIGINT NOT NULL REFERENCES curriculum.chapters(id),
    skill_id         BIGINT NOT NULL REFERENCES curriculum.skills(id),
    PRIMARY KEY (chapter_id, skill_id)
);

-- Prerequisites: directed edges, unique; SCC cycles preserved (0..* dependent side, AUDIT 2A)
CREATE TABLE curriculum.skill_prerequisites (
    skill_id                BIGINT NOT NULL REFERENCES curriculum.skills(id),
    prerequisite_skill_id   BIGINT NOT NULL REFERENCES curriculum.skills(id),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (skill_id, prerequisite_skill_id),
    CHECK (skill_id <> prerequisite_skill_id)
);

-- CourseSummary: covers 1..* skills; a skill has 0..1 summary
CREATE TABLE curriculum.course_summaries (
    id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id               UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    concept_summary_latex  TEXT NOT NULL,
    key_theorems_latex      TEXT,
    worked_examples_latex    TEXT,
    curriculum_version      VARCHAR(50) NOT NULL DEFAULT 'tc-biof-2026',
    last_updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE curriculum.course_summary_skills (
    summary_id      BIGINT NOT NULL REFERENCES curriculum.course_summaries(id),
    skill_id         BIGINT NOT NULL REFERENCES curriculum.skills(id),
    PRIMARY KEY (summary_id, skill_id)
);
-- (skill at most one summary enforced by unique index)
CREATE UNIQUE INDEX idx_one_summary_per_skill
    ON curriculum.course_summary_skills(skill_id);

-- =====================================================================
-- Schema: content (owner: content-service)
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS content;

CREATE TABLE content.exercises (
    id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id               UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    import_key              VARCHAR(100) NOT NULL UNIQUE,   -- idempotent import
    title                   VARCHAR(500) NOT NULL,
    statement_latex         TEXT NOT NULL,
    solution_latex         TEXT,                            -- NULL => needs_solution
    difficulty              VARCHAR(20) NOT NULL CHECK (difficulty IN
                            ('FOUNDATIONAL','INTERMEDIATE','ADVANCED','EXAM_CHALLENGE')),
    in_program              BOOLEAN NOT NULL DEFAULT TRUE,
    needs_review            BOOLEAN NOT NULL DEFAULT TRUE,
    needs_solution          BOOLEAN NOT NULL DEFAULT FALSE,
    needs_hint_authoring    BOOLEAN NOT NULL DEFAULT TRUE,
    sympy_parseable         BOOLEAN,
    language                VARCHAR(10) NOT NULL DEFAULT 'fr',
    -- provenance (HANDOFF)
    origin                  VARCHAR(20) NOT NULL CHECK (origin IN
                            ('IMPORTED','PROFESSOR_CREATED','AI_GENERATED')),
    source_url              TEXT,
    acquisition_timestamp   TIMESTAMPTZ,
    author_user_id          BIGINT REFERENCES users.users(id),  -- optional professor author
    -- scoring fields (Exercise directly owns totalPoints; no Rubric entity)
    total_points            NUMERIC(6,2) CHECK (total_points IS NULL OR total_points > 0),
    grading_notes           TEXT,
    rubric_version          VARCHAR(50),
    -- versioning + publication
    version                 BIGINT NOT NULL DEFAULT 1,
    publication_state       VARCHAR(30) NOT NULL DEFAULT 'DRAFT' CHECK (publication_state IN
                            ('DRAFT','PENDING_VALIDATION','PUBLISHED','WITHDRAWN')),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_exercises_state ON content.exercises(publication_state, in_program);
CREATE INDEX idx_exercises_chapter_lookup ON content.exercises(public_id);

CREATE TABLE content.exercise_skills (
    exercise_id     BIGINT NOT NULL REFERENCES content.exercises(id) ON DELETE CASCADE,
    skill_id         BIGINT NOT NULL REFERENCES curriculum.skills(id),
    PRIMARY KEY (exercise_id, skill_id)
);

-- RubricStep: 1..* per exercise; criterion-level records (no separate Rubric)
CREATE TABLE content.rubric_steps (
    id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    exercise_id             BIGINT NOT NULL REFERENCES content.exercises(id) ON DELETE CASCADE,
    rubric_version          VARCHAR(50) NOT NULL,
    step_number             INT NOT NULL,
    description             TEXT,
    expected_result_latex   TEXT,
    sympy_validation_rule   TEXT,           -- NULL => NARRATIVE criterion (AUDIT 3A)
    applicability           VARCHAR(10) NOT NULL DEFAULT 'NARRATIVE'
                            CHECK (applicability IN ('SYMBOLIC','NARRATIVE')),
    allocated_points       NUMERIC(6,2) NOT NULL CHECK (allocated_points > 0),
    source                  VARCHAR(20) NOT NULL DEFAULT 'IMPORTED_DRAFT'
                            CHECK (source IN ('IMPORTED_DRAFT','PROFESSOR','AI_DRAFT')),
    scoring_guidance        TEXT,           -- required for NARRATIVE criteria
    UNIQUE (exercise_id, rubric_version, step_number),
    CHECK (applicability <> 'NARRATIVE' OR scoring_guidance IS NOT NULL
           OR description IS NOT NULL)      -- narrative guidance present
);

-- Hints: shared by 1..* exercises (junction), 3 ordered levels (BR-03)
CREATE TABLE content.hints (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id       UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    hint_type       VARCHAR(20) NOT NULL CHECK (hint_type IN
                    ('CONCEPT_CLUE','METHOD_HINT','FIRST_STEP_START')),
    step_order      SMALLINT NOT NULL CHECK (step_order IN (1,2,3)),
    content_latex   TEXT NOT NULL,
    source          VARCHAR(10) NOT NULL DEFAULT 'AUTHORED'
                    CHECK (source IN ('EXTRACTED','AUTHORED')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE content.exercise_hints (
    exercise_id     BIGINT NOT NULL REFERENCES content.exercises(id) ON DELETE CASCADE,
    hint_id         BIGINT NOT NULL REFERENCES content.hints(id),
    PRIMARY KEY (exercise_id, hint_id)
);

-- Publication validation history (§0.8): every check recorded
CREATE TABLE content.publication_checks (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    exercise_id     BIGINT NOT NULL REFERENCES content.exercises(id) ON DELETE CASCADE,
    check_name      VARCHAR(100) NOT NULL,
    outcome         VARCHAR(20) NOT NULL CHECK (outcome IN ('PASS','FAIL','INCONCLUSIVE','NOT_APPLICABLE')),
    detail          TEXT,
    checked_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_pubchecks_exercise ON content.publication_checks(exercise_id, outcome);

-- Provenance metadata (generation model/prompt versions; no student data)
CREATE TABLE content.generation_metadata (
    exercise_id     BIGINT PRIMARY KEY REFERENCES content.exercises(id) ON DELETE CASCADE,
    model           VARCHAR(100),
    prompt_version  VARCHAR(50),
    generated_at    TIMESTAMPTZ
);

-- =====================================================================
-- Schema: progress (owner: progress-service)
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS progress;

CREATE TABLE progress.submissions (
    id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id               UUID NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    student_user_id         BIGINT NOT NULL REFERENCES users.users(id),
    exercise_id             BIGINT NOT NULL REFERENCES content.exercises(id),
    -- pinned versions at submission (HANDOFF)
    exercise_version        BIGINT NOT NULL,
    rubric_version          VARCHAR(50),
    status                  VARCHAR(20) NOT NULL DEFAULT 'SUBMITTED' CHECK (status IN
                            ('SUBMITTED','PROCESSING','GRADED','FLAGGED','SURRENDERED')),
    revision                INT NOT NULL DEFAULT 1,
    idempotency_key          VARCHAR(100) UNIQUE,
    submitted_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_submissions_student ON progress.submissions(student_user_id, status);
CREATE INDEX idx_submissions_exercise ON progress.submissions(exercise_id);

-- Ordered working lines (Submission owns 0..* lines; >=1 to grade)
CREATE TABLE progress.submission_steps (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    submission_id   BIGINT NOT NULL REFERENCES progress.submissions(id) ON DELETE CASCADE,
    line_number     INT NOT NULL,
    working_latex   TEXT NOT NULL,
    revision        INT NOT NULL DEFAULT 1,
    is_clarified    BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (submission_id, revision, line_number)
);

-- Pinned linked skills at submission (multi-skill attribution, applied once)
CREATE TABLE progress.submission_skills (
    submission_id   BIGINT NOT NULL REFERENCES progress.submissions(id) ON DELETE CASCADE,
    skill_id        BIGINT NOT NULL REFERENCES curriculum.skills(id),
    PRIMARY KEY (submission_id, skill_id)
);

-- Mastery (EMV 0.7*old + 0.3*ratio; missing row => mastery 0)
CREATE TABLE progress.student_skill_progress (
    student_user_id     BIGINT NOT NULL REFERENCES users.users(id),
    skill_id            BIGINT NOT NULL REFERENCES curriculum.skills(id),
    mastery_level       NUMERIC(4,3) NOT NULL DEFAULT 0 CHECK (mastery_level >= 0 AND mastery_level <= 1),
    attempts_count      INT NOT NULL DEFAULT 0,
    success_count       INT NOT NULL DEFAULT 0,
    last_practiced_at   TIMESTAMPTZ,
    PRIMARY KEY (student_user_id, skill_id)
);

-- Finalization receipts: one per submission, applied once, replay-safe
CREATE TABLE progress.finalization_receipts (
    submission_id   BIGINT PRIMARY KEY REFERENCES progress.submissions(id),
    total_score     NUMERIC(6,2) NOT NULL,
    max_score       NUMERIC(6,2) NOT NULL,
    finalized_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (submission_id)
);

-- Event outbox (grade+outbox in one transaction)
CREATE TABLE progress.outbox_events (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id         UUID NOT NULL UNIQUE,
    event_type      VARCHAR(50) NOT NULL,
    aggregate_id    VARCHAR(100) NOT NULL,
    occurred_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    published       BOOLEAN NOT NULL DEFAULT FALSE,
    published_at    TIMESTAMPTZ,
    payload         JSONB NOT NULL
);
CREATE INDEX idx_outbox_unpublished ON progress.outbox_events(published) WHERE NOT published;

CREATE TABLE progress.adaptive_recommendations (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_user_id BIGINT NOT NULL REFERENCES users.users(id),
    exercise_id     BIGINT NOT NULL REFERENCES content.exercises(id),
    priority_rank   SMALLINT NOT NULL CHECK (priority_rank BETWEEN 1 AND 5),
    rationale       TEXT,
    generated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (student_user_id, exercise_id, generated_at)
);

-- =====================================================================
-- Schema: grading (owner: grading-service)
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS grading;

CREATE TABLE grading.grading_feedback (
    id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    submission_id           BIGINT NOT NULL REFERENCES progress.submissions(id),
    revision                INT NOT NULL,
    total_score             NUMERIC(6,2),
    max_possible_score      NUMERIC(6,2),
    sympy_verified          BOOLEAN,
    status                  VARCHAR(20) NOT NULL CHECK (status IN ('PROCESSING','FLAGGED','GRADED')),
    uncertainty_reasons     TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (submission_id, revision)
);

-- StepEvaluation: one per criterion, references evidence lines (0..*)
CREATE TABLE grading.step_evaluations (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    feedback_id         BIGINT NOT NULL REFERENCES grading.grading_feedback(id) ON DELETE CASCADE,
    rubric_step_id       BIGINT NOT NULL REFERENCES content.rubric_steps(id),
    obtained_score       NUMERIC(6,2) NOT NULL,
    verification_outcome VARCHAR(20) NOT NULL CHECK (verification_outcome IN
                        ('EQUIVALENT','NOT_EQUIVALENT','INCONCLUSIVE','NOT_APPLICABLE')),
    error_category       VARCHAR(20) CHECK (error_category IN
                        ('CALCULATION','CONCEPTUAL','METHODOLOGICAL','NOTATION')),
    evidence_lines       INT[],          -- supporting submission line numbers
    pedagogical_explanation_latex TEXT,
    justification        TEXT            -- required to finalize a mark
);

-- Grading outbox: feedback+event in one transaction
CREATE TABLE grading.outbox_events (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id         UUID NOT NULL UNIQUE,
    event_type      VARCHAR(50) NOT NULL,
    aggregate_id    VARCHAR(100) NOT NULL,
    occurred_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    published       BOOLEAN NOT NULL DEFAULT FALSE,
    published_at    TIMESTAMPTZ,
    payload         JSONB NOT NULL
);

COMMIT;
