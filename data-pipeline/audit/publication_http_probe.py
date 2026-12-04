"""Read-only WSGI routes for the isolated Phase 0 publication proof."""
import json
from http import HTTPStatus
from urllib.parse import parse_qs

from publication_storage_probe import browse, lookup, retrieve
from publish_curated_library import reviewed_courses


def create_app(connection, qdrant, collection, embed):
    """Bind the application to explicitly supplied disposable stores."""

    def app(environ, start_response):
        method, path = environ["REQUEST_METHOD"], environ["PATH_INFO"]
        status = HTTPStatus.OK
        if method != "GET":
            status, result = HTTPStatus.METHOD_NOT_ALLOWED, {"error": "method_not_allowed"}
        elif path == "/api/v1/courses":
            result = {"items": reviewed_courses(connection)}
        elif path == "/api/v1/exercises":
            result = {"items": browse(connection)}
        elif path.startswith("/api/v1/exercises/"):
            result = lookup(connection, path.removeprefix("/api/v1/exercises/"))
            if result is None:
                status, result = HTTPStatus.NOT_FOUND, {"error": "exercise_not_found"}
        elif path == "/api/v1/tutor/retrieval":
            values = parse_qs(environ.get("QUERY_STRING", ""), max_num_fields=8)
            query = values.get("q", [""])[0].strip()
            if not query or len(query) > 1000:
                status, result = HTTPStatus.BAD_REQUEST, {"error": "invalid_query"}
            else:
                result = {"items": retrieve(connection, qdrant, collection, embed(query))}
        else:
            status, result = HTTPStatus.NOT_FOUND, {"error": "route_not_found"}
        body = json.dumps(result, ensure_ascii=False, default=str).encode("utf-8")
        start_response(f"{status.value} {status.phrase}", [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
        ])
        return [body]

    return app
