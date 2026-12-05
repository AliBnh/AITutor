CREATE TABLE content.reviewed_hint_versions (
    exercise_id BIGINT NOT NULL,
    hint_id BIGINT NOT NULL,
    exercise_version BIGINT NOT NULL CHECK (exercise_version > 0),
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (exercise_id, hint_id, exercise_version),
    FOREIGN KEY (exercise_id, hint_id) REFERENCES content.exercise_hints (exercise_id, hint_id)
        ON DELETE CASCADE
);
