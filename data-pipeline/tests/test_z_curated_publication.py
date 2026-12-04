"""Exercise the full curated library with migrated PostgreSQL and local Qdrant."""
from collections import Counter
import json
import os
import sys
from pathlib import Path
from wsgiref.util import setup_testing_defaults

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / part) for part in ("audit", "ingester")]


def test_full_curated_library_validates_and_reaches_student_routes(tmp_path, monkeypatch):
    url = os.getenv("AITUTOR_DISPOSABLE_REPLAY_DB")
    if not url:
        pytest.skip("Requires a disposable PostgreSQL database with all migrations")

    from qdrant_client import QdrantClient, models
    from sqlalchemy import create_engine, text
    import db_ingester
    from build_reference_cases import build_cases
    from deliver_publication_outbox import deliver_pending
    from export_curated_drafts import export_drafts
    from publication_http_probe import create_app
    from publish_curated_library import publish_curated_library

    staging = tmp_path / "staging"
    export_drafts(staging)
    monkeypatch.setattr(db_ingester, "STAGING", staging)
    assert db_ingester.ingest(url)
    assert db_ingester.ingest(url)

    engine = create_engine(url)
    index = QdrantClient(path=str(tmp_path / "index"))
    index.create_collection("student", vectors_config=models.VectorParams(
        size=2, distance=models.Distance.COSINE))
    try:
        with engine.begin() as connection:
            keys = connection.execute(text("""
                SELECT public_id, import_key FROM content.exercises WHERE import_key LIKE 'curated-%'
            """)).all()
            assert len(keys) == 150
            reserved = {"curated-" + case["group_id"] for case in build_cases()}
            assert not reserved.intersection(key for _, key in keys)
            id_by_key = {key: str(public_id) for public_id, key in keys}

            def query_vector(query):
                return [1.0, 0.0] if query == "programme" else [-1.0, 0.0]

            app = create_app(connection, index, "student", query_vector)

            def get(path, query=""):
                env = {}
                setup_testing_defaults(env)
                env.update(PATH_INFO=path, QUERY_STRING=query)
                seen = []
                response = app(env, lambda status, headers: seen.append(status))
                return int(seen[0].split()[0]), json.loads(b"".join(response))

            browse_url = "/api/v1/exercises"
            retrieve_url = "/api/v1/tutor/retrieval"
            assert get(browse_url) == (200, {"items": []})
            damaged = "curated-N01-01"
            item_url = f"{browse_url}/{id_by_key[damaged]}"
            original = connection.execute(text("""
                UPDATE content.exercises SET needs_solution=TRUE
                 WHERE import_key=:key RETURNING statement_latex
            """), {"key": damaged}).scalar_one()

            outcomes = publish_curated_library(connection)
            assert Counter(outcomes.values()) == {"PASS": 149, "FAIL": 1}
            assert outcomes == publish_curated_library(connection)
            assert get(item_url)[0] == 404
            assert len(get(browse_url)[1]["items"]) == 149

            connection.execute(text("""
                UPDATE content.exercises
                   SET version=version+1, needs_solution=FALSE, publication_state='DRAFT'
                 WHERE import_key=:key
            """), {"key": damaged})
            assert Counter(publish_curated_library(connection).values()) == {"PASS": 150}
            assert get(item_url)[1]["statement_latex"] == original
            assert deliver_pending(connection, index, "student", lambda _: [1.0, 0.0], 200) == 150
            assert deliver_pending(connection, index, "student", lambda _: [1.0, 0.0], 200) == 0

            assert index.count("student", exact=True).count == 150
            assert len(get(browse_url)[1]["items"]) == 150
            assert get(retrieve_url, "q=programme")[1]["items"]
            assert get(retrieve_url, "q=hors-programme") == (200, {"items": []})
            assert {course["chapter"] for course in get("/api/v1/courses")[1]["items"]} == set(range(1, 16))
    finally:
        index.close()
        engine.dispose()


def test_real_nomic_retrieval_on_curriculum_and_foreign_queries():
    fastembed = pytest.importorskip("fastembed")
    from qdrant_client import QdrantClient, models
    from publication_storage_probe import student_filter

    try:
        embedder = fastembed.TextEmbedding(
            "nomic-ai/nomic-embed-text-v1.5", local_files_only=True, threads=2,
        )
    except (OSError, ValueError) as exc:
        pytest.skip(f"The local Nomic embedding model is required: {exc}")
    exercise = "Déterminer P de degré 2 tel que P(0)=2 et P(1)=4 et P(-1)=6."
    foreign = "Calculer une intégrale par parties et déterminer une primitive."
    passages = list(embedder.passage_embed([exercise, foreign]))
    questions = [
        "Polynôme de degré 2 connaissant P(0)=2, P(1)=4 et P(-1)=6",
        "Exercice sur P(0), P(1) et P(-1) d'un polynôme du second degré",
        "Intégration par parties dans les primitives",
        "Transcription de la musique baroque",
    ]
    queries = list(embedder.query_embed(questions))
    index = QdrantClient(":memory:")
    try:
        index.create_collection("student", vectors_config=models.VectorParams(
            size=768, distance=models.Distance.COSINE))
        index.upsert("student", [models.PointStruct(
            id=identifier, vector=vector.tolist(),
            payload={"track": "TRONC_COMMUN_BIOF", "in_program": identifier == 1,
                     "publication_state": "PUBLISHED"},
        ) for identifier, vector in enumerate(passages, 1)])
        matches = [[hit.id for hit in index.query_points(
            "student", query=query.tolist(), query_filter=student_filter(),
            score_threshold=0.65,
        ).points] for query in queries]
    finally:
        index.close()
    assert matches == [[1], [1], [], []]
