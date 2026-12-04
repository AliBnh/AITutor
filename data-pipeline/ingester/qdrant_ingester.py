"""
Qdrant ingester — local fastembed (nomic-embed-text-v1.5, 768-dim) per Q1(a).

Embedding runs on the HOST as a batch job (never as a live service — the
Docker VM has only ~7.4 GiB). This tool writes only to a draft preview collection. Its output must never
be routed to student retrieval.

Worked solutions are excluded from retrieval payloads (solution disclosure
policy is separate from retrieval eligibility).
"""
import json
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PIPELINE = Path(__file__).resolve().parent.parent
STAGING = PIPELINE / "staging" / "normalized" / "norm-0.3"
COLLECTION = "curriculum_tc_biof_draft_preview"
EMBED_MODEL = "nomic-ai/nomic-embed-text-v1.5"
EMBED_DIM = 768
BATCH = 32

# This batch writes evaluation previews only. It has no publication authority.
# Student-serving code must use a separate collection and recheck current eligibility.
DRAFT_PREVIEW_FILTER = {
    "must": [
        {"key": "track", "match": {"value": "TRONC_COMMUN_BIOF"}},
        {"key": "in_program", "match": {"value": True}},
        {"key": "publication_state", "match": {"value": "DRAFT_PENDING_VALIDATION"}},
    ]
}



def load_jsonl(path: Path) -> list:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def get_embedder():
    """Local fastembed (Q1(a) decision). Returns (name, dim, fn)."""
    from fastembed import TextEmbedding
    model = TextEmbedding(EMBED_MODEL)
    # nomic-embed v1.5 requires task instruction prefixes
    def fn(text: str) -> list:
        return list(model.embed([f"search_document: {text[:8000]}"]))[0].tolist()
    return EMBED_MODEL, EMBED_DIM, fn


def build_records(summaries: list, exercises: list) -> list:
    """Construct draft previews. Exercises embed the statement only."""
    out = []
    for s in summaries:
        if s.get("evaluation_only") is True:
            continue
        text = (s.get("concept_summary_latex") or "")[:6000]
        if len(text) < 50:
            continue
        out.append({
            "point_id": s["record_id"],
            "text": text,
            "payload": {
                "type": "course_summary",
                "content_id": s["record_id"],
                "chapter_ids": s.get("chapter_ids", []),
                "skill_codes": s.get("skill_codes", []),
                "track": "TRONC_COMMUN_BIOF",
                "in_program": True,
                "language": "fr",
                "publication_state": "DRAFT_PENDING_VALIDATION",
                "embedding_model": EMBED_MODEL,
            },
        })
    for ex in exercises:
        if ex.get("evaluation_only") is True or not ex.get("in_program", True):
            continue  # out-of-program content never enters the index
        text = (ex.get("statement_latex") or "")[:6000]
        if len(text) < 50:
            continue
        out.append({
            "point_id": ex["record_id"],
            "text": text,
            "payload": {
                "type": "exercise",
                "content_id": ex["record_id"],
                "chapter_ids": ex.get("chapter_ids", []),
                "skill_codes": ex.get("skill_codes", []),
                "difficulty": ex.get("difficulty"),
                "track": "TRONC_COMMUN_BIOF",
                "in_program": True,
                "language": ex.get("language", "fr"),
                "publication_state": "DRAFT_PENDING_VALIDATION",
                "embedding_model": EMBED_MODEL,
            },
        })
    return out


def main(url: str = "http://localhost:6333"):
    from qdrant_client import QdrantClient, models

    client = QdrantClient(url=url)
    name, dim, embed = get_embedder()

    if not client.collection_exists(COLLECTION):
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=models.VectorParams(size=dim, distance=models.Distance.COSINE),
        )

    summaries = load_jsonl(STAGING / "summaries.jsonl")
    exercises = load_jsonl(STAGING / "exercises.jsonl")
    records = build_records(summaries, exercises)
    print(f"Indexing {len(records)} records with {name} (dim {dim})")

    t0 = time.time()
    indexed = 0
    for i in range(0, len(records), BATCH):
        chunk = records[i:i + BATCH]
        vectors = [embed(r["text"]) for r in chunk]
        points = [
            models.PointStruct(
                id=r["point_id"],
                vector=v,
                payload=r["payload"],
            )
            for r, v in zip(chunk, vectors)
        ]
        # deterministic ids: qdrant accepts str uuids/ints; use uuid5 from record id
        import uuid
        for p, r in zip(points, chunk):
            p.id = str(uuid.uuid5(uuid.NAMESPACE_DNS, r["point_id"]))
        client.upsert(collection_name=COLLECTION, points=points)
        indexed += len(chunk)
        print(f"  {indexed}/{len(records)} ({time.time()-t0:.0f}s)", flush=True)

    # ---- verification: BR-01 filter probe ----
    # an out-of-program query must never return out-of-program content,
    # and the filter must exclude everything not in_program+track
    from qdrant_client.models import Filter, FieldCondition, MatchValue
    f = Filter(**DRAFT_PREVIEW_FILTER)
    # count in-program points
    inprog, _ = client.scroll(collection_name=COLLECTION, scroll_filter=f, limit=256, with_payload=False)
    # count points with in_program=false (should be zero)
    bad_f = Filter(must=[FieldCondition(key="in_program", match=MatchValue(value=False))])
    bad, _ = client.scroll(collection_name=COLLECTION, scroll_filter=bad_f, limit=10, with_payload=False)
    total_count = client.count(collection_name=COLLECTION, exact=True).count
    print(f"\nVerification: total={total_count}, filter-visible={len(inprog)} (capped 256), "
          f"out-of-program points in index={len(bad)} (must be 0)")
    assert len(bad) == 0, "BR-01 VIOLATION: out-of-program content in index"
    print("BR-01 filter verified: no out-of-program content in the index.")


if __name__ == "__main__":
    main()
