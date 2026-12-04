"""Read-side queries for the isolated Chapter 7 publication acceptance test."""
from uuid import UUID

from sqlalchemy import text

TRACK = "TRONC_COMMUN_BIOF"


def student_filter():
    from qdrant_client.models import FieldCondition, Filter, MatchValue

    return Filter(must=[
        FieldCondition(key="track", match=MatchValue(value=TRACK)),
        FieldCondition(key="in_program", match=MatchValue(value=True)),
        FieldCondition(key="publication_state", match=MatchValue(value="PUBLISHED")),
    ])


PUBLIC_ROWS = """
    SELECT e.public_id, e.version, e.statement_latex
      FROM content.exercises e
      JOIN content.version_publication_decisions d
        ON d.exercise_id = e.id AND d.exercise_version = e.version
     WHERE e.in_program AND e.publication_state = 'PUBLISHED' AND d.outcome = 'PASS'
"""


def browse(connection):
    return [dict(row) for row in connection.execute(
        text(PUBLIC_ROWS + " ORDER BY e.public_id")
    ).mappings()]


def lookup(connection, public_id):
    try:
        identifier = UUID(str(public_id))
    except (TypeError, ValueError):
        return None
    row = connection.execute(
        text(PUBLIC_ROWS + " AND e.public_id = :id"), {"id": identifier}
    ).mappings().one_or_none()
    return dict(row) if row else None


def retrieve(connection, qdrant, collection, query_vector, *, minimum_score=0.65):
    hits = qdrant.query_points(
        collection, query=query_vector, query_filter=student_filter(),
        with_payload=True, limit=20, score_threshold=minimum_score,
    ).points
    visible = []
    seen = set()
    for hit in hits:
        payload = hit.payload or {}
        version = payload.get("version")
        if type(version) is not int:
            continue
        row = lookup(connection, payload.get("content_id"))
        if row is None or row["version"] != version or row["public_id"] in seen:
            continue
        seen.add(row["public_id"])
        visible.append(row)
    return visible
