"""
SQLite-backed URL and stage registry for the AITutor data pipeline.

This is the resumability backbone: every fetch, extraction, normalization,
validation, and ingestion is recorded here with stage status, attempt counts,
timestamps, errors, and output hashes. A crash at any point resumes cleanly:
RUNNING jobs with expired leases are reclaimed, SUCCEEDED jobs are skipped,
and unchanged content is never re-downloaded or reprocessed.

Per workflow §0.2 and storage-map.md registry contract.
"""
import hashlib
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

STATE_DIR = Path(__file__).resolve().parent
DB_PATH = STATE_DIR / "registry.sqlite3"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def content_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


SCHEMA_SQL = """
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS resources (
    resource_id      TEXT PRIMARY KEY,          -- alloschool-element-NNNN
    source_url        TEXT NOT NULL,
    title             TEXT,
    chapter_ids       TEXT,                      -- JSON array
    resource_type     TEXT,
    content_category  TEXT,
    created_at        TEXT NOT NULL,
    updated_at        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS urls (
    url_hash          TEXT PRIMARY KEY,          -- sha256(url)[:20]
    url               TEXT NOT NULL UNIQUE,
    resource_id       TEXT,                      -- FK resources (nullable: figures, PDFs)
    first_seen_at     TEXT NOT NULL,
    last_checked_at   TEXT
);

-- One row per (source, stage, version). The pipeline checks this table
-- before doing any work: SUCCEEDED rows with matching versions are skipped.
CREATE TABLE IF NOT EXISTS stage_jobs (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    job_key           TEXT NOT NULL UNIQUE,      -- sha256(source_hash + stage + versions)
    resource_id       TEXT,
    source_hash       TEXT,                      -- sha256 of input bytes (raw content)
    stage             TEXT NOT NULL,             -- fetch | extract | normalize | validate | ingest | index
    stage_version     TEXT NOT NULL,             -- parser/schema/config version for this stage
    status            TEXT NOT NULL DEFAULT 'PENDING',
        -- PENDING | RUNNING | SUCCEEDED | RETRYABLE_ERROR | QUARANTINED
        -- ACCESS_RESTRICTED | OUT_OF_SCOPE | UNSUPPORTED | SUPERSEDED
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    max_attempts      INTEGER NOT NULL DEFAULT 3,
    lease_owner       TEXT,
    lease_expires_at  REAL,
    created_at        TEXT NOT NULL,
    started_at        TEXT,
    completed_at       TEXT,
    error_code        TEXT,
    error_detail      TEXT,
    output_hash       TEXT,                      -- sha256 of stage output bytes
    output_path       TEXT
);

CREATE INDEX IF NOT EXISTS idx_stage_jobs_stage ON stage_jobs(stage, status);
CREATE INDEX IF NOT EXISTS idx_stage_jobs_resource ON stage_jobs(resource_id, stage);
CREATE INDEX IF NOT EXISTS idx_stage_jobs_lease ON stage_jobs(status, lease_expires_at);

CREATE TABLE IF NOT EXISTS snapshots (
    sha256            TEXT PRIMARY KEY,          -- content hash of fetched bytes
    url               TEXT NOT NULL,
    resource_id       TEXT,
    bytes             INTEGER NOT NULL,
    content_type      TEXT,
    fetched_at        TEXT NOT NULL,
    evidence_path     TEXT                       -- relative path to raw object
);

CREATE TABLE IF NOT EXISTS validation_findings (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id         TEXT NOT NULL,
    record_type       TEXT NOT NULL,
    check_name        TEXT NOT NULL,
    outcome           TEXT NOT NULL,             -- PASS | FAIL | INCONCLUSIVE | NOT_APPLICABLE
    detail            TEXT,
    created_at        TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_findings_record ON validation_findings(record_id, outcome);

CREATE TABLE IF NOT EXISTS import_receipts (
    record_id         TEXT PRIMARY KEY,
    target_store      TEXT NOT NULL,             -- postgres | qdrant | minio
    imported_at       TEXT NOT NULL,
    content_version   TEXT,
    idempotency_key   TEXT NOT NULL UNIQUE
);
"""


class Registry:
    def __init__(self, db_path: Path = DB_PATH):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA_SQL)
        self.conn.commit()

    # ------------------------------------------------------------------
    # Resources
    # ------------------------------------------------------------------
    def upsert_resource(self, resource_id: str, source_url: str, title: str,
                        chapter_ids, resource_type: str, content_category: str):
        now = now_iso()
        self.conn.execute(
            """
            INSERT INTO resources (resource_id, source_url, title, chapter_ids,
                                   resource_type, content_category, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(resource_id) DO UPDATE SET
                title = excluded.title,
                chapter_ids = excluded.chapter_ids,
                resource_type = excluded.resource_type,
                content_category = excluded.content_category,
                updated_at = excluded.updated_at
            """,
            (resource_id, source_url, title,
             json.dumps(chapter_ids or []), resource_type, content_category, now, now),
        )
        self.conn.commit()

    def get_resource(self, resource_id: str) -> Optional[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM resources WHERE resource_id = ?", (resource_id,)
        ).fetchone()

    # ------------------------------------------------------------------
    # URLs
    # ------------------------------------------------------------------
    def register_url(self, url: str, resource_id: Optional[str] = None) -> str:
        url_hash = hashlib.sha256(url.encode()).hexdigest()[:20]
        self.conn.execute(
            """
            INSERT INTO urls (url_hash, url, resource_id, first_seen_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(url) DO UPDATE SET last_checked_at = excluded.first_seen_at
            """,
            (url_hash, url, resource_id, now_iso()),
        )
        self.conn.commit()
        return url_hash

    def url_seen(self, url: str) -> bool:
        row = self.conn.execute("SELECT 1 FROM urls WHERE url = ?", (url,)).fetchone()
        return row is not None

    # ------------------------------------------------------------------
    # Snapshots (fetched bytes)
    # ------------------------------------------------------------------
    def record_snapshot(self, sha256: str, url: str, resource_id: Optional[str],
                        size: int, content_type: str, evidence_path: str):
        self.conn.execute(
            """
            INSERT INTO snapshots (sha256, url, resource_id, bytes, content_type,
                                    fetched_at, evidence_path)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(sha256) DO UPDATE SET
                url = excluded.url,
                fetched_at = excluded.fetched_at
            """,
            (sha256, url, resource_id, size, content_type, now_iso(), evidence_path),
        )
        self.conn.commit()

    def snapshot_exists(self, sha256: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM snapshots WHERE sha256 = ?", (sha256,)
        ).fetchone() is not None

    # ------------------------------------------------------------------
    # Stage jobs — the resumability core
    # ------------------------------------------------------------------
    def make_job_key(self, source_hash: str, stage: str, stage_version: str) -> str:
        raw = f"{source_hash}|{stage}|{stage_version}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]

    def get_stage_job(self, job_key: str) -> Optional[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM stage_jobs WHERE job_key = ?", (job_key,)
        ).fetchone()

    def stage_succeeded(self, job_key: str) -> bool:
        row = self.get_stage_job(job_key)
        return row is not None and row["status"] == "SUCCEEDED"

    def start_stage_job(self, job_key: str, resource_id: Optional[str],
                        source_hash: str, stage: str, stage_version: str,
                        lease_owner: str = "pipeline", lease_seconds: float = 3600.0,
                        *, force_succeeded: bool = False) -> bool:
        """Atomically claim new, retryable, or expired work."""
        stamp = now_iso()
        now = time.time()
        claimed = self.conn.execute("""
            INSERT INTO stage_jobs
               (job_key, resource_id, source_hash, stage, stage_version, status,
                attempt_count, max_attempts, lease_owner, lease_expires_at,
                created_at, started_at)
            VALUES (?, ?, ?, ?, ?, 'RUNNING', 1, 3, ?, ?, ?, ?)
            ON CONFLICT(job_key) DO UPDATE SET
                status = 'RUNNING',
                attempt_count = CASE WHEN stage_jobs.status = 'SUCCEEDED'
                    THEN 1 ELSE stage_jobs.attempt_count + 1 END,
                lease_owner = excluded.lease_owner,
                lease_expires_at = excluded.lease_expires_at,
                started_at = excluded.started_at
            WHERE stage_jobs.status = 'PENDING'
               OR (stage_jobs.status = 'RETRYABLE_ERROR'
                   AND stage_jobs.attempt_count < stage_jobs.max_attempts)
               OR (stage_jobs.status = 'RUNNING'
                   AND COALESCE(stage_jobs.lease_expires_at, 0) <= ?)
               OR (stage_jobs.status = 'SUCCEEDED' AND ?)
        """, (job_key, resource_id, source_hash, stage, stage_version,
              lease_owner, now + lease_seconds, stamp, stamp, now, int(force_succeeded)))
        if not claimed.rowcount:
            self.conn.execute("""
                UPDATE stage_jobs SET status = 'QUARANTINED'
                 WHERE job_key = ? AND status = 'RETRYABLE_ERROR'
                   AND attempt_count >= max_attempts
            """, (job_key,))
        self.conn.commit()
        return bool(claimed.rowcount)

    def complete_stage_job(self, job_key: str, output_hash: str = None,
                           output_path: str = None):
        self.conn.execute(
            """UPDATE stage_jobs
               SET status = 'SUCCEEDED', completed_at = ?, lease_expires_at = NULL,
                   output_hash = ?, output_path = ?, error_code = NULL, error_detail = NULL
               WHERE job_key = ?""",
            (now_iso(), output_hash, output_path, job_key),
        )
        self.conn.commit()

    def fail_stage_job(self, job_key: str, error_code: str, error_detail: str,
                       terminal: bool = False, terminal_status: str = None):
        status = terminal_status if (terminal and terminal_status) else "RETRYABLE_ERROR"
        self.conn.execute(
            """UPDATE stage_jobs
               SET status = ?, completed_at = ?, error_code = ?, error_detail = ?,
                   lease_expires_at = NULL
               WHERE job_key = ?""",
            (status, now_iso() if terminal else None, error_code, error_detail, job_key),
        )
        self.conn.commit()

    def supersede_stage_jobs(self, resource_id: str, stage: str, from_version: str):
        """When a parser/schema version changes, old downstream jobs are SUPERSEDED."""
        self.conn.execute(
            """UPDATE stage_jobs SET status = 'SUPERSEDED'
               WHERE resource_id = ? AND stage = ? AND stage_version != ?""",
            (resource_id, stage, from_version),
        )
        self.conn.commit()

    # ------------------------------------------------------------------
    # Validation findings
    # ------------------------------------------------------------------
    def record_finding(self, record_id: str, record_type: str, check_name: str,
                       outcome: str, detail: str = ""):
        self.conn.execute(
            """INSERT INTO validation_findings
               (record_id, record_type, check_name, outcome, detail, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (record_id, record_type, check_name, outcome, detail, now_iso()),
        )
        self.conn.commit()

    # ------------------------------------------------------------------
    # Import receipts (idempotent ingestion)
    # ------------------------------------------------------------------
    def record_import(self, record_id: str, target_store: str,
                      content_version: str, idempotency_key: str) -> bool:
        """Returns False if this record was already imported (idempotent skip)."""
        try:
            self.conn.execute(
                """INSERT INTO import_receipts
                   (record_id, target_store, imported_at, content_version, idempotency_key)
                   VALUES (?, ?, ?, ?, ?)""",
                (record_id, target_store, now_iso(), content_version, idempotency_key),
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def import_done(self, record_id: str, target_store: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM import_receipts WHERE record_id = ? AND target_store = ?",
            (record_id, target_store),
        ).fetchone() is not None

    # ------------------------------------------------------------------
    # Reporting
    # ------------------------------------------------------------------
    def stage_summary(self) -> dict:
        rows = self.conn.execute(
            "SELECT stage, status, COUNT(*) AS n FROM stage_jobs GROUP BY stage, status"
        ).fetchall()
        out = {}
        for r in rows:
            out.setdefault(r["stage"], {})[r["status"]] = r["n"]
        return out

    def close(self):
        self.conn.close()


if __name__ == "__main__":
    # Self-test: create the registry, run a mini stage lifecycle, verify resumability.
    reg = Registry()
    print("Registry initialized at", DB_PATH)

    # Simulate a resource and a fetch stage job
    reg.upsert_resource("test-element-1", "https://example.com/element/1",
                        "Test", [7], "pdf_document", "course")
    key = reg.make_job_key("abc123", "fetch", "v1")
    claimed = reg.start_stage_job(key, "test-element-1", "abc123", "fetch", "v1")
    assert claimed, "first claim must succeed"
    claimed_again = reg.start_stage_job(key, "test-element-1", "abc123", "fetch", "v1")
    assert not claimed_again, "second claim while RUNNING with live lease must fail"
    reg.complete_stage_job(key, output_hash="out123")
    claimed_after = reg.start_stage_job(key, "test-element-1", "abc123", "fetch", "v1")
    assert not claimed_after, "claim after SUCCEEDED must fail (idempotent skip)"

    # Retryable error path
    key2 = reg.make_job_key("def456", "fetch", "v1")
    assert reg.start_stage_job(key2, None, "def456", "fetch", "v1")
    reg.fail_stage_job(key2, "HTTP_503", "service unavailable")
    assert reg.start_stage_job(key2, None, "def456", "fetch", "v1"), "retry must be claimable"

    print("Self-test passed: claim/lease/complete/retry lifecycle verified.")
    print("Stage summary:", reg.stage_summary())
    reg.close()
