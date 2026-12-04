import json
import os
from pathlib import Path
import sys

import pytest

PIPELINE = Path(__file__).resolve().parents[1]
for directory in ("structurer", "ingester"):
    sys.path.insert(0, str(PIPELINE / directory))

import db_ingester
import mapper
import normalize


def test_normalization_replay(tmp_path, monkeypatch):
    from url_registry import Registry

    state = tmp_path / "state"
    staged = tmp_path / "staged"
    staged.mkdir()
    raw = tmp_path / "source.html"
    raw.write_text("original", encoding="utf-8")
    db = state / "registry.sqlite3"
    reg = Registry(db)
    digest = normalize.hashlib.sha256(raw.read_bytes()).hexdigest()
    reg.record_snapshot(digest, "https://example.test", "source", 8, "text/html", raw.name)
    reg.close()
    monkeypatch.setattr(normalize, "Registry", lambda: Registry(db))
    monkeypatch.setattr(normalize, "PIPELINE", tmp_path)
    monkeypatch.setattr(normalize, "STAGING", staged)
    monkeypatch.setattr(mapper, "STAGING", staged)
    monkeypatch.setattr(db_ingester, "STAGING", staged)
    monkeypatch.setattr(normalize, "load_manifest", lambda: [{
        "resource_type": "html_mathml_document", "resource_id": "source",
        "source_url": "https://example.test",
    }])
    monkeypatch.setattr(normalize, "validate_record", lambda record: {"valid": True})
    monkeypatch.setattr(normalize, "map_mathml_slide", lambda *args: [{
        "record_type": "exercise", "record_id": "exercise-1", "chapter_ids": [7],
        "statement_latex": raw.read_text(encoding="utf-8"),
    }])
    normalize.main()
    first = (staged / "build_manifest.json").read_bytes()
    normalize.main()
    assert (staged / "build_manifest.json").read_bytes() == first
    assert len(db_ingester.load_import_batch()[1]) == 1

    def interrupt(name, records):
        if name == "exercises.jsonl":
            raise OSError("simulated interruption")
        return mapper.write_jsonl(name, records)

    with monkeypatch.context() as patch:
        patch.setattr(normalize, "write_jsonl", interrupt)
        with pytest.raises(OSError, match="interruption"):
            normalize.main()
    with pytest.raises(RuntimeError, match="did not finish"):
        db_ingester.load_import_batch()
    normalize.main()
    assert (staged / "build_manifest.json").read_bytes() == first
    raw.write_text("changed", encoding="utf-8")
    normalize.main()
    assert (staged / "build_manifest.json").read_bytes() != first
    assert db_ingester.load_import_batch()[1][0]["statement_latex"] == "changed"


def test_postgres_rollback_and_retry(tmp_path, monkeypatch):
    url = os.getenv("AITUTOR_DISPOSABLE_REPLAY_DB")
    if not url:
        pytest.skip("Requires a newly migrated disposable PostgreSQL database")
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import DBAPIError

    monkeypatch.setattr(db_ingester, "STAGING", tmp_path)
    exercises = tmp_path / "exercises.jsonl"
    summary = {"record_id": "replay-summary", "concept_summary_latex": "Résumé"}
    valid = {"record_id": "replay-exercise", "title": "Test", "statement_latex": "x+1"}
    invalid = {**valid, "record_id": "replay-invalid", "difficulty": "invalid"}
    (tmp_path / "summaries.jsonl").write_text(json.dumps(summary), encoding="utf-8")
    exercises.write_text("\n".join(map(json.dumps, [valid, invalid])), encoding="utf-8")
    engine = create_engine(url)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM content.exercises")).scalar() == 0
        assert connection.execute(text("SELECT count(*) FROM curriculum.course_summaries")).scalar() == 0
    with pytest.raises(DBAPIError):
        db_ingester.ingest(url)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM content.exercises")).scalar() == 0
    exercises.write_text(json.dumps(valid), encoding="utf-8")
    assert db_ingester.ingest(url)
    assert db_ingester.ingest(url)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM content.exercises")).scalar() == 1
        assert connection.execute(text("SELECT count(*) FROM curriculum.course_summaries")).scalar() == 1
    engine.dispose()
