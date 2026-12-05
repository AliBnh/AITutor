ALTER TABLE progress.submissions ADD COLUMN grading_requested_at timestamptz;
CREATE TABLE progress.clarification_requests (
    submission_id bigint NOT NULL REFERENCES progress.submissions(id),
    request_id uuid NOT NULL,
    base_revision integer NOT NULL,
    PRIMARY KEY (submission_id, request_id)
);
ALTER TABLE progress.student_skill_progress ADD COLUMN finalized_count integer NOT NULL DEFAULT 0;
CREATE UNIQUE INDEX step_evaluation_once ON grading.step_evaluations(feedback_id, rubric_step_id);
CREATE TABLE grading.quarantined_deliveries (
    topic text NOT NULL,
    partition_id integer NOT NULL,
    message_offset bigint NOT NULL,
    payload bytea NOT NULL,
    PRIMARY KEY(topic,partition_id,message_offset)
);
CREATE TABLE grading.professor_reviews (
    submission_id bigint PRIMARY KEY REFERENCES progress.submissions(id),
    revision integer NOT NULL,
    professor_user_id bigint NOT NULL REFERENCES users.users(id),
    marks jsonb NOT NULL,
    reviewed_at timestamptz NOT NULL DEFAULT now()
);

WITH pending AS (
    UPDATE progress.submissions
    SET grading_requested_at=now()
    WHERE status='SUBMITTED' AND revision=1 AND grading_requested_at IS NULL
    RETURNING id,public_id,student_user_id,submitted_at,revision
), attempts AS (
    INSERT INTO progress.student_skill_progress(student_user_id,skill_id,attempts_count,last_practiced_at)
    SELECT p.student_user_id,ss.skill_id,count(*),max(p.submitted_at)
    FROM pending p JOIN progress.submission_skills ss ON ss.submission_id=p.id
    GROUP BY p.student_user_id,ss.skill_id
    ON CONFLICT (student_user_id,skill_id) DO UPDATE SET
      attempts_count=progress.student_skill_progress.attempts_count+EXCLUDED.attempts_count,
      last_practiced_at=GREATEST(progress.student_skill_progress.last_practiced_at,EXCLUDED.last_practiced_at)
)
INSERT INTO progress.outbox_events(event_id,event_type,aggregate_id,payload)
SELECT gen_random_uuid(),'submission.created',public_id::text,
       jsonb_build_object('submissionId',public_id,'revision',revision)
FROM pending;
