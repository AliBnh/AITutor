"""Relay durable events and handle grading deliveries idempotently."""
import json
import logging
import os
import random
import time
from uuid import UUID

from sqlalchemy import text

from common import engine, rows
from grading_advice import advice_for
from grading_rules import grade
from grading_store import lock_attempt, store_grade

logger = logging.getLogger("aitutor.grading")
TOPICS = ("submission.created", "grading.completed")


class InvalidEnvelope(ValueError):
    pass


def evaluate(db, attempt, revision):
    lock_attempt(db, attempt)
    selected = rows(db, """SELECT s.id,s.public_id,s.revision,s.status,s.exercise_id,s.exercise_version,
        s.rubric_version,e.import_key,
        CASE WHEN e.version=s.exercise_version THEN e.statement_latex
             ELSE snapshot.snapshot->>'statement_latex' END AS statement_latex
        FROM progress.submissions s JOIN content.exercises e ON e.id=s.exercise_id
        LEFT JOIN content.exercise_revision_snapshots snapshot
          ON snapshot.exercise_id=e.id AND snapshot.exercise_version=s.exercise_version
        WHERE s.public_id=:attempt""", attempt=attempt)
    if not selected:
        return
    submission = selected[0]
    if submission["revision"] != revision or submission["status"] not in ("SUBMITTED", "PROCESSING"):
        return
    criteria = rows(db, """SELECT id,step_number,allocated_points,sympy_validation_rule,scoring_guidance
        FROM content.rubric_steps WHERE exercise_id=:exercise_id AND rubric_version=:rubric_version
        ORDER BY step_number""", **submission)
    if not criteria:
        db.execute(text("""INSERT INTO grading.grading_feedback(submission_id,revision,status,uncertainty_reasons)
            VALUES (:id,:revision,'FLAGGED','Le barème associé est indisponible.')"""), submission)
        db.execute(text("""UPDATE progress.submissions SET status='FLAGGED',updated_at=now() WHERE id=:id"""), submission)
        return
    steps = rows(db, """SELECT line_number,working_latex FROM progress.submission_steps
        WHERE submission_id=:id AND revision=:revision ORDER BY line_number""", **submission)
    store_grade(db, submission, grade(criteria, steps, submission))


def apply_finalization(db, attempt, revision):
    lock_attempt(db, attempt)
    db.execute(text("""WITH accepted AS (
        INSERT INTO progress.finalization_receipts(submission_id,total_score,max_score)
        SELECT s.id,f.total_score,f.max_possible_score FROM progress.submissions s
        JOIN grading.grading_feedback f ON f.submission_id=s.id AND f.revision=s.revision
        WHERE s.public_id=:attempt AND s.revision=:revision AND s.status='GRADED'
          AND f.status='GRADED' AND f.max_possible_score>0
        ON CONFLICT (submission_id) DO NOTHING RETURNING *
    )
    UPDATE progress.student_skill_progress p SET
        mastery_level=.7*p.mastery_level + .3*(a.total_score/a.max_score),
        finalized_count=p.finalized_count+1, success_count=p.success_count+(a.total_score=a.max_score)::integer
    FROM accepted a JOIN progress.submissions s ON s.id=a.submission_id
    JOIN progress.submission_skills ss ON ss.submission_id=s.id
    WHERE p.student_user_id=s.student_user_id AND p.skill_id=ss.skill_id"""),
        {"attempt": attempt, "revision": revision})


def relay(db, producer, prefix=""):
    for schema, event_type in zip(("progress", "grading"), TOPICS, strict=True):
        pending = rows(db, f"""SELECT id,event_id,event_type,aggregate_id,occurred_at,payload
            FROM {schema}.outbox_events WHERE NOT published AND event_type=:event
            ORDER BY id LIMIT 10 FOR UPDATE SKIP LOCKED""", event=event_type)
        for event in pending:
            envelope = {"schemaVersion": 1, "eventId": str(event["event_id"]), "eventType": event["event_type"],
                        "aggregateId": event["aggregate_id"], "aggregateRevision": event["payload"]["revision"],
                        "occurredAt": event["occurred_at"].isoformat(), "correlationId": event["aggregate_id"],
                        "payload": event["payload"]}
            producer.send(prefix + event["event_type"], key=event["aggregate_id"].encode(),
                          value=json.dumps(envelope).encode()).get(timeout=8)
            db.execute(text(f"UPDATE {schema}.outbox_events SET published=true,published_at=now() WHERE id=:id"),
                       {"id": event["id"]})


def parse_envelope(topic, raw):
    try:
        event = json.loads(raw)
        attempt = UUID(event["aggregateId"])
        revision = event["aggregateRevision"]
        if (topic not in TOPICS or event["eventType"] != topic or event["schemaVersion"] != 1
                or type(revision) is not int or revision < 1):
            raise ValueError("Unexpected grading event envelope")
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise InvalidEnvelope("Invalid grading envelope") from exc
    return attempt, revision


def consume(topic, raw):
    attempt, revision = parse_envelope(topic, raw)
    if topic == TOPICS[0]:
        with engine().begin() as db:
            db.execute(text("""UPDATE progress.submissions SET status='PROCESSING',updated_at=now()
                WHERE public_id=:attempt AND revision=:revision AND status='SUBMITTED'"""),
                {"attempt": attempt, "revision": revision})
        operation = evaluate
    else:
        operation = apply_finalization
    with engine().begin() as db:
        operation(db, attempt, revision)
    if topic == TOPICS[0] and os.getenv("GROQ_API_KEY"):
        try:
            enrich_feedback(attempt, revision)
        except Exception as exc:
            # Advisory feedback cannot hold a Kafka offset or block a grade.
            logger.warning("Optional grading advice unavailable: %s", type(exc).__name__)


def enrich_feedback(attempt, revision):
    params = {"attempt": attempt, "revision": revision}
    with engine().begin() as db:
        claimed = rows(db, """UPDATE grading.grading_feedback f SET advice_attempted=true
            FROM progress.submissions s WHERE s.public_id=:attempt AND s.revision=:revision
            AND s.status='FLAGGED' AND f.submission_id=s.id AND f.revision=s.revision
            AND f.status='FLAGGED' AND NOT f.advice_attempted RETURNING f.id,f.submission_id""", **params)
        if not claimed:
            return
        report = claimed[0]
        eligible = rows(db, """SELECT e.id,COALESCE(r.scoring_guidance,r.description) AS guidance
            FROM grading.step_evaluations e JOIN content.rubric_steps r ON r.id=e.rubric_step_id
            WHERE e.feedback_id=:id AND e.verification_outcome='INCONCLUSIVE' AND r.applicability='NARRATIVE'
            ORDER BY r.step_number LIMIT 1""", id=report["id"])
        if not eligible:
            return
        working = rows(db, """SELECT working_latex FROM progress.submission_steps
            WHERE submission_id=:id AND revision=:revision ORDER BY line_number""",
            id=report["submission_id"], revision=revision)
    advice = advice_for(eligible[0], working)
    if not advice:
        return
    with engine().begin() as db:
        lock_attempt(db, attempt)
        db.execute(text("""UPDATE grading.step_evaluations e SET pedagogical_explanation_latex=:advice
            FROM grading.grading_feedback f JOIN progress.submissions s ON s.id=f.submission_id
            WHERE e.id=:id AND e.feedback_id=f.id AND e.verification_outcome='INCONCLUSIVE'
            AND s.public_id=:attempt AND s.revision=:revision AND f.revision=s.revision
            AND s.status='FLAGGED' AND f.status='FLAGGED'"""),
            {**params, "id": eligible[0]["id"], "advice": advice})


def main():
    from kafka import KafkaConsumer, KafkaProducer
    from kafka.errors import KafkaError

    logging.basicConfig(level=logging.INFO)
    brokers = os.environ["AITUTOR_KAFKA_BOOTSTRAP"]
    prefix = os.environ.get("AITUTOR_KAFKA_TOPIC_PREFIX", "")
    consumer = KafkaConsumer(*(prefix + topic for topic in TOPICS), bootstrap_servers=brokers, enable_auto_commit=False,
                             group_id=os.environ.get("AITUTOR_GRADING_GROUP", "aitutor-phase4"),
                             auto_offset_reset="earliest")
    producer = KafkaProducer(bootstrap_servers=brokers, acks="all", max_block_ms=8000)
    failures = 0
    try:
        while True:
            try:
                with engine().begin() as db:
                    relay(db, producer, prefix)
                batches = consumer.poll(timeout_ms=500, max_records=1)
                for partition, events in batches.items():
                    record = events[0]
                    try:
                        try:
                            consume(record.topic.removeprefix(prefix), record.value)
                        except InvalidEnvelope:
                            logger.error("Invalid grading envelope on %s partition %s offset %s",
                                         record.topic, record.partition, record.offset)
                            with engine().begin() as db:
                                db.execute(text("""INSERT INTO grading.quarantined_deliveries
                                    VALUES (:topic,:partition,:offset,:payload) ON CONFLICT DO NOTHING"""),
                                    {"topic": record.topic, "partition": record.partition, "offset": record.offset,
                                     "payload": record.value or b""})
                        consumer.commit()
                    except Exception:
                        consumer.seek(partition, record.offset)
                        raise
                failures = 0
            except Exception as exc:
                logger.warning("Grading delivery will retry after %s", type(exc).__name__)
                if isinstance(exc, KafkaError):
                    raise
                failures = min(failures + 1, 5)
                time.sleep(min(30, 2 ** failures) + random.random())
    finally:
        consumer.close()
        producer.close(timeout=5)


if __name__ == "__main__":
    main()
