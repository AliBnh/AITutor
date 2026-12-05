"""Internal hybrid retrieval over eligible curriculum exercises."""
from collections import Counter
from functools import lru_cache
import hmac
import math
import os
import re
import unicodedata
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

import pipeline  # noqa: F401
from common import configure, engine, rows
from deliver_publication_outbox import point_id
from publication_storage_probe import student_filter

app = FastAPI(title="AITutor curriculum retrieval")
configure(app)
TRACK = "TRONC_COMMUN_BIOF"
STOP = set("une les des est sont dans avec pour que sur par aux ses son mes ces soit quelle quel quelles quels "
           "exercice expliquer montrer comment calculer trouver donner resoudre faire peux peux tu moi vous "
           "voudrais aide besoin cours chapitre et de du la le un en ne si ce ou il on plus x y".split())
OUTSIDE = re.compile(r"\b(?:integrales?|primitives?|derivee?s?|equations? differentielles?|"
                     r"transformation de fourier|transformee de fourier|matrices?|nombres complexes|"
                     r"series de taylor|limite d une suite)\b")


def normalize(value):
    return " ".join(re.findall(r"[a-z0-9]+", "".join(char for char in unicodedata.normalize("NFD", value.lower())
             if unicodedata.category(char) != "Mn")))


def words(value):
    return [token.rstrip("s") for token in normalize(value).split() if len(token) >= 3 and token not in STOP]


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    track: str = Field(default=TRACK, max_length=80)
    skill_code: str | None = Field(default=None, max_length=50)
    difficulty: str | None = Field(default=None, max_length=20)


class Retrieval(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=1000)
    filters: Filters = Field(default_factory=Filters)
    mode: Literal["hybrid", "lexical"] = "hybrid"
    anchor: UUID | None = None


@lru_cache
def qdrant():
    return QdrantClient(url=os.environ["QDRANT_URL"], timeout=5)


def collection():
    return os.getenv("AITUTOR_VECTOR_COLLECTION", "phase2_validated_exercises")


@lru_cache
def embedder():
    from fastembed import TextEmbedding

    return TextEmbedding("nomic-ai/nomic-embed-text-v1.5", threads=2,
                         local_files_only=os.getenv("AITUTOR_MODELS_OFFLINE", "1") == "1")


@lru_cache
def reranker():
    from fastembed.rerank.cross_encoder import TextCrossEncoder
    from provision_models import WEIGHT, pinned_snapshot, provision_reranker

    snapshot = pinned_snapshot()
    if not (snapshot / WEIGHT).is_file() and os.getenv("AITUTOR_MODELS_OFFLINE", "1") == "0":
        snapshot = provision_reranker()
    if not (snapshot / WEIGHT).is_file():
        raise RuntimeError("The pinned reranker must be provisioned before retrieval")
    return TextCrossEncoder("BAAI/bge-reranker-v2-m3-int8", threads=2,
                            local_files_only=True, specific_model_path=str(snapshot))


def model_scores(query, documents):
    return list(reranker().rerank(query, documents))


def lookup(db, identifier):
    try:
        key = UUID(str(identifier))
    except (TypeError, ValueError):
        return None
    result = rows(db, """SELECT public_id,version,statement_latex FROM content.eligible_tc_exercises
        WHERE public_id=:id""", id=key)
    return next(iter(result), None)


def candidates(db, filters):
    return rows(db, """SELECT e.public_id,e.title,e.version,e.statement_latex
        FROM content.eligible_tc_exercises e WHERE
        (CAST(:difficulty AS text) IS NULL OR e.difficulty=:difficulty)
        AND (CAST(:skill AS text) IS NULL OR EXISTS (
            SELECT 1 FROM content.exercise_skills es JOIN curriculum.skills s ON s.id=es.skill_id
            WHERE es.exercise_id=e.id AND s.code=:skill
        )) ORDER BY e.public_id""", skill=filters.skill_code, difficulty=filters.difficulty)


def sparse_rank(query, catalogue):
    terms = set(words(query))
    if not terms or not catalogue:
        return []
    documents = [(key, Counter(words(row["title"] + " " + row["statement_latex"]))) for key, row in catalogue.items()]
    n = len(documents)
    mean_length = max(1, sum(sum(frequency.values()) for _, frequency in documents) / n)
    df = {term: sum(term in freq for _, freq in documents) for term in terms}
    ranking = []
    for key, freq in documents:
        length = sum(freq.values())
        score = sum(math.log1p((n - df[term] + .5) / (df[term] + .5)) * freq[term] * 2.2 /
                    (freq[term] + 1.2 * (.25 + .75 * length / mean_length))
                    for term in terms if term in freq)
        if score >= 1.25:
            ranking.append((score, key))
    return [key for _, key in sorted(ranking, key=lambda item: (-item[0], item[1]))[:20]]


def search(body, document_rows, dense_hits, rerank):
    """Fuse dense and lexical ranks, then rerank the union using a bounded cross-encoder call."""
    catalogue = {str(row["public_id"]): row for row in document_rows}
    sparse = sparse_rank(body.query, catalogue)
    dense = []
    for hit in dense_hits:
        payload = hit.payload or {}
        key = str(payload.get("content_id"))
        row = catalogue.get(key)
        if row is None or payload.get("version") != row["version"] or key in dense:
            continue
        if hit.score >= 0.74 or key in sparse:
            dense.append(key)
    scores = Counter()
    for ranking in (sparse, dense):
        for i, key in enumerate(ranking, 1):
            scores[key] += 1 / (60 + i)
    selection = sorted(scores, key=lambda key: (-scores[key], key))[:12]
    if not selection:
        return []
    passages = [catalogue[key]["title"] + "\n" + catalogue[key]["statement_latex"] for key in selection]
    relevance = rerank(body.query, passages)
    order = sorted(zip(selection, relevance, strict=True), key=lambda pair: (-float(pair[1]), -scores[pair[0]], pair[0]))
    return [{"id": catalogue[key]["public_id"], "version": catalogue[key]["version"],
             "statementLatex": catalogue[key]["statement_latex"]} for key, _ in order[:5]]


def dense_candidates(document_rows, client, vector, index_name):
    allowed = student_filter()
    allowed.must.append(models.HasIdCondition(has_id=[
        point_id(row["public_id"], row["version"]) for row in document_rows
    ]))
    return client.query_points(index_name, query=vector, query_filter=allowed,
                               with_payload=True, limit=30).points


@app.post("/internal/rag/retrieve")
def retrieve(body: Retrieval, internal: str = Header(default="", alias="X-AITutor-Internal")):
    key = os.environ["AITUTOR_INTERNAL_KEY"]
    if len(key) < 32 or not hmac.compare_digest(key.encode(), internal.encode()):
        raise HTTPException(401, "invalid_service")
    if body.filters.track != TRACK or OUTSIDE.search(normalize(body.query)):
        return {"status": "OUT_OF_PROGRAM", "items": []}
    try:
        with engine().connect() as db:
            documents = candidates(db, body.filters)
        if not documents:
            return {"status": "INSUFFICIENT_CONTEXT", "items": []}
        if body.mode == "lexical":
            catalogue = {str(row["public_id"]): row for row in documents}
            selected = sparse_rank(body.query, catalogue)
            if body.anchor is not None:
                anchor = str(body.anchor)
                if anchor not in catalogue:
                    return {"status": "INSUFFICIENT_CONTEXT", "items": []}
                selected = [anchor, *(key for key in selected if key != anchor)]
            return {"status": "OK" if selected else "INSUFFICIENT_CONTEXT", "items": [
                {"id": row["public_id"], "version": row["version"], "statementLatex": row["statement_latex"]}
                for row in (catalogue[key] for key in selected[:5])
            ]}
        vector = next(embedder().query_embed(body.query)).tolist()
        hits = dense_candidates(documents, qdrant(), vector, collection())
        found = search(body, documents, hits, model_scores)
        with engine().connect() as db:
            latest = {row["public_id"]: row["version"] for row in candidates(db, body.filters)}
            current = [result for result in found if latest.get(result["id"]) == result["version"]]
    except (OSError, RuntimeError, ValueError, ResponseHandlingException, UnexpectedResponse) as exc:
        raise HTTPException(503, "dependency_unavailable") from exc
    return {"status": "OK" if current else "INSUFFICIENT_CONTEXT", "items": current}
