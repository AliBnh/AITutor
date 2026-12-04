BEGIN;

-- Append-only validation attestations. The current exercise version is still
-- selected by content.exercises.version; older decisions stay queryable.
CREATE TABLE content.version_publication_decisions (
    exercise_id BIGINT NOT NULL REFERENCES content.exercises(id),
    exercise_version BIGINT NOT NULL CHECK (exercise_version > 0),
    evidence_sha256 CHAR(64) NOT NULL CHECK (evidence_sha256 ~ '^[a-f0-9]{64}$'),
    outcome TEXT NOT NULL CHECK (outcome IN ('PASS', 'FAIL', 'INCONCLUSIVE')),
    decided_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (exercise_id, exercise_version)
);

CREATE TABLE content.publication_outbox (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    exercise_id BIGINT NOT NULL,
    exercise_version BIGINT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('UPSERT', 'REMOVE')),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ,
    FOREIGN KEY (exercise_id, exercise_version)
        REFERENCES content.version_publication_decisions(exercise_id, exercise_version),
    UNIQUE (exercise_id, exercise_version, action)
);
CREATE INDEX publication_outbox_pending ON content.publication_outbox(id)
    WHERE delivered_at IS NULL;

COMMIT;
