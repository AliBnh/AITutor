"""Publication isolation through PostgreSQL reads and a local Qdrant index."""
import json
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "audit"))


def test_storage_excludes_wrong_and_stale_exercise_versions(tmp_path):
    url = os.environ.get("AITUTOR_DISPOSABLE_REPLAY_DB")
    if not url:
        pytest.skip("Requires a disposable PostgreSQL database with all migrations")
    from qdrant_client import QdrantClient, models
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import DBAPIError

    from polynomial_publication_probe import QuadraticVersion
    from deliver_publication_outbox import deliver_pending
    from publication_transaction import commit_quadratic_decision, withdraw
    from publication_storage_probe import TRACK
    from publication_http_probe import create_app
    from wsgiref.util import setup_testing_defaults
    from wsgiref.validate import validator

    engine = create_engine(url)
    index = QdrantClient(path=str(tmp_path / "vectors"))
    index.create_collection("quadratic", vectors_config=models.VectorParams(
        size=2, distance=models.Distance.COSINE))
    query = [1.0, 0.0]
    observations = (("0", "2"), ("1", "4"), ("-1", "6"))
    statement = "Déterminer P de degré 2 tel que P(0)=2 et P(1)=4 et P(-1)=6."
    rubric = (("Modèle et constante", 1), ("Système", 1), ("Résolution et contrôle", 2))

    with engine.connect() as connection:
        transaction = connection.begin()
        app = validator(create_app(connection, index, "quadratic", lambda _: query))

        def get(path):
            environ = {}
            setup_testing_defaults(environ)
            environ["PATH_INFO"], _, environ["QUERY_STRING"] = path.partition("?")
            statuses = []
            response = app(environ, lambda status, headers, exc_info=None: statuses.append(status))
            try:
                payload = json.loads(b"".join(response))
            finally:
                response.close()
            return int(statuses[0].split()[0]), payload

        try:
            exercise_id, public_id = connection.execute(text("""
                INSERT INTO content.exercises
                    (import_key, title, statement_latex, difficulty, origin, total_points, source_url, rubric_version)
                VALUES ('phase0-publication-probe', 'Polynôme', :statement,
                        'INTERMEDIATE', 'AI_GENERATED', 4, :source, 'phase0-v1')
                RETURNING id, public_id
            """), {"statement": statement,
                   "source": "workspace:curated/ch07-polynomes.md#L07-10"}).one()

            connection.execute(text("""
                INSERT INTO content.rubric_steps
                    (exercise_id, rubric_version, step_number, allocated_points, source, scoring_guidance)
                VALUES (:exercise_id, 'phase0-v1', :step, :points, 'AI_DRAFT', :label)
            """), [{"exercise_id": exercise_id, "step": index,
                     "points": points, "label": label}
                    for index, (label, points) in enumerate(rubric, 1)])

            def check_and_index(version, coefficients, payload_state):
                candidate = QuadraticVersion(
                    str(public_id), version, statement, observations, coefficients,
                    rubric, 4, "workspace:curated/ch07-polynomes.md#L07-10",
                )
                connection.execute(text("""
                    UPDATE content.exercises SET version=:version,
                        publication_state='DRAFT', solution_latex=:solution WHERE id=:id
                """), {"id": exercise_id, "version": version,
                       "solution": json.dumps(coefficients, ensure_ascii=False)})
                result = commit_quadratic_decision(connection, candidate)
                assert result == ("FAIL" if version == 1 else "PASS")
                assert commit_quadratic_decision(connection, candidate) == result
                if version == 1:
                    index.upsert("quadratic", [models.PointStruct(
                        id=version, vector=query,
                        payload={"track": TRACK, "in_program": True,
                                 "publication_state": payload_state,
                                 "content_id": str(public_id), "version": version},
                    )])


            item_url = f"/api/v1/exercises/{public_id}"
            browse_url = "/api/v1/exercises"
            retrieval_url = "/api/v1/tutor/retrieval?q=polynome"
            # Deliberately inject an erroneously labelled vector.
            check_and_index(1, ("3", "1", "2"), "PUBLISHED")
            assert get(item_url)[0] == 404
            assert get(browse_url) == (200, {"items": []})
            assert get(retrieval_url) == (200, {"items": []})

            check_and_index(2, ("3", "-1", "2"), "PUBLISHED")
            expected = {"public_id": str(public_id), "version": 2,
                        "statement_latex": statement}
            assert get(retrieval_url) == (200, {"items": []})
            delivery_transaction = connection.begin_nested()
            assert deliver_pending(connection, index, "quadratic", lambda _: query) == 1
            delivery_transaction.rollback()  # Qdrant accepted the write before the DB commit.
            assert index.count("quadratic", exact=True).count == 2
            assert deliver_pending(connection, index, "quadratic", lambda _: query) == 1
            assert index.count("quadratic", exact=True).count == 2
            assert deliver_pending(connection, index, "quadratic", lambda _: query) == 0
            assert get(item_url) == (200, expected)
            assert get(browse_url) == (200, {"items": [expected]})
            assert get(retrieval_url) == (200, {"items": [expected]})

            for mutation in (
                "UPDATE content.exercises SET statement_latex='Unreviewed' WHERE id=:id",
                "UPDATE content.rubric_steps SET scoring_guidance='Unreviewed' WHERE exercise_id=:id",
                "UPDATE content.exercises SET version=1, publication_state='DRAFT' WHERE id=:id",
            ):
                with pytest.raises(DBAPIError), connection.begin_nested():
                    connection.execute(text(mutation), {"id": exercise_id})
                assert get(item_url) == (200, expected)

            assert withdraw(connection, exercise_id, 2)
            assert not withdraw(connection, exercise_id, 2)
            with pytest.raises(DBAPIError), connection.begin_nested():
                connection.execute(text(
                    "UPDATE content.exercises SET publication_state='PUBLISHED' WHERE id=:id"
                ), {"id": exercise_id})
            events = connection.execute(text("""
                SELECT exercise_version, action FROM content.publication_outbox
                WHERE exercise_id=:id ORDER BY id
            """), {"id": exercise_id}).all()
            assert events == [(2, "UPSERT"), (2, "REMOVE")]
            assert get(retrieval_url) == (200, {"items": []})
            assert deliver_pending(connection, index, "quadratic", lambda _: query) == 1
            assert index.count("quadratic", exact=True).count == 1  # injected stale test point only
            assert get(item_url)[0] == 404
            assert get(browse_url) == (200, {"items": []})
            assert get(retrieval_url) == (200, {"items": []})
        finally:
            transaction.rollback()
            index.close()
    engine.dispose()
