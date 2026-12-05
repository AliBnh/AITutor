"""Replay publication events into a supplied Phase 0 Qdrant collection."""
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import text

from publication_storage_probe import TRACK, lookup


def point_id(public_id, version):
    return str(uuid5(NAMESPACE_URL, f"aitutor:exercise:{public_id}:{version}"))


def deliver_pending(connection, client, collection, embed, batch_size=50, *, find_current=lookup):
    """Deliver a bounded batch. Call in a transaction and retry failed batches.

    Qdrant writes have deterministic IDs and wait for acknowledgement before
    PostgreSQL marks delivery. The read path separately checks the current
    version, including during the interval between withdrawal and deletion.
    """
    if not 1 <= batch_size <= 500:
        raise ValueError("Invalid outbox batch size")
    from qdrant_client import models

    events = connection.execute(text("""
        SELECT o.id, o.exercise_id, o.exercise_version, o.action, e.public_id
          FROM content.publication_outbox o
          JOIN content.exercises e ON e.id=o.exercise_id
         WHERE o.delivered_at IS NULL
         ORDER BY o.id LIMIT :limit
         FOR UPDATE OF o SKIP LOCKED
    """), {"limit": batch_size}).mappings().all()
    # Serialize delivery against revision and withdrawal of the same exercise.
    connection.execute(text("""
        SELECT id FROM content.exercises WHERE id=ANY(:ids) ORDER BY id FOR SHARE
    """), {"ids": sorted({event["exercise_id"] for event in events})})
    for event in events:
        version = event["exercise_version"]
        identifier = event["public_id"]
        vector_id = point_id(identifier, version)
        current = find_current(connection, identifier)
        if event["action"] == "UPSERT" and current and current["version"] == version:
            client.upsert(collection, points=[models.PointStruct(
                id=vector_id, vector=embed(current["statement_latex"]),
                payload={"content_id": str(identifier), "version": version,
                         "track": TRACK, "in_program": True,
                         "publication_state": "PUBLISHED"},
            )], wait=True)
        else:
            client.delete(collection, points_selector=models.PointIdsList(points=[vector_id]), wait=True)
        connection.execute(text("""
            UPDATE content.publication_outbox SET delivered_at=now() WHERE id=:id
        """), {"id": event["id"]})
    return len(events)
