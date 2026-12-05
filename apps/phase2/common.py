"""Database and identity boundary shared by the Phase 2 service entry points."""
import json
import os
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import UUID

from fastapi import Depends, HTTPException, Request as ApiRequest
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError, OperationalError


@lru_cache
def engine():
    return create_engine(database_url(), pool_pre_ping=True, pool_size=4, max_overflow=2)


def database_url():
    return os.getenv("DATABASE_URL") or URL.create(
        "postgresql", username=os.environ["AITUTOR_DB_USER"],
        password=os.environ["AITUTOR_DB_PASSWORD"], host=os.environ["AITUTOR_DB_HOST"],
        database=os.getenv("AITUTOR_DB_NAME", "aitutor"),
    )


def rows(db, sql, **params):
    return [dict(row) for row in db.execute(text(sql), params).mappings()]


def one(db, sql, **params):
    row = db.execute(text(sql), params).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, "unavailable")
    return dict(row)


def identity(request: ApiRequest):
    bearer = request.headers.get("Authorization", "")
    if not bearer.startswith("Bearer ") or len(bearer) > 4096:
        raise HTTPException(401, "invalid_token")
    service = os.environ["AITUTOR_USER_URL"].rstrip("/")
    check = Request(service + "/internal/identity", headers={
        "Authorization": bearer, "X-AITutor-Internal": os.environ["AITUTOR_INTERNAL_KEY"]})
    try:
        with urlopen(check, timeout=4) as response:
            payload = json.load(response)
            return {"id": UUID(payload["id"]), "roles": set(payload["roles"])}
    except HTTPError as exc:
        raise HTTPException(exc.code if exc.code in (401, 403) else 503, "account_unavailable") from exc
    except (URLError, TimeoutError, ValueError, TypeError, KeyError) as exc:
        raise HTTPException(503, "account_unavailable") from exc


def professor(actor=Depends(identity)):
    if "PROFESSOR" not in actor["roles"]:
        raise HTTPException(403, "role_denied")
    return actor


def configure(app):
    @app.exception_handler(HTTPException)
    def api_error(_, exc):
        return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})

    @app.exception_handler(IntegrityError)
    def conflict(_, __):
        return JSONResponse(status_code=409, content={"error": "constraint_conflict"})

    @app.exception_handler(OperationalError)
    def dependency_error(_, __):
        return JSONResponse(status_code=503, content={"error": "dependency_unavailable"})
