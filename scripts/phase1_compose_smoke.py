"""Start the actual Phase 1 images without touching an existing Compose project."""
import json
import os
import secrets
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.error import URLError
from urllib.request import urlopen
from uuid import uuid4

from phase1_acceptance import port, request, assert_response, PASSWORD


ROOT = Path(__file__).resolve().parents[1]


def main():
    project = f"aitutor-phase1-compose-{uuid4().hex[:8]}"
    web_port = port()
    origin = f"http://127.0.0.1:{web_port}"
    env = dict(os.environ, AITUTOR_DB_PASSWORD=secrets.token_hex(24),
               AITUTOR_MINIO_USER="phase1-test", AITUTOR_MINIO_PASSWORD=secrets.token_hex(24),
               AITUTOR_JWT_KEY=secrets.token_hex(32), AITUTOR_INTERNAL_KEY=secrets.token_hex(32),
               AITUTOR_WEB_ORIGIN=origin, AITUTOR_SECURE_COOKIE="false")
    command = ["docker", "compose", "-p", project]
    source = command + ["-f", "infra/docker/docker-compose.yml", "-f",
                        "infra/docker/docker-compose.app.yml", "config", "--format", "json"]
    settings = json.loads(subprocess.run(source, cwd=ROOT, env=env, check=True,
                                         capture_output=True).stdout)
    services = settings["services"]
    for name in list(services):
        if name not in {"postgres", "redis", "user-service", "gateway", "web"}:
            del services[name]
            continue
        services[name].pop("container_name", None)
        services[name].pop("ports", None)
    services["web"]["ports"] = [{"host_ip": "127.0.0.1", "target": 80,
                                 "published": str(web_port), "protocol": "tcp"}]
    used = {entry["source"] for service in services.values() for entry in service.get("volumes", [])
            if entry["type"] == "volume"}
    settings["volumes"] = {name: value for name, value in settings["volumes"].items() if name in used}
    with TemporaryDirectory(prefix=project) as temp:
        config = Path(temp) / "compose.json"
        config.write_text(json.dumps(settings), encoding="utf-8")
        def compose(*args, **kwargs):
            return subprocess.run(command + ["-f", str(config), *args], cwd=ROOT, env=env, check=True, **kwargs)
        try:
            compose("up", "-d", "--build", "--wait", "--wait-timeout", "150")
            for attempt in range(30):
                try:
                    with urlopen(origin, timeout=3) as result:
                        assert result.status == 200 and b"<!doctype html>" in result.read().lower()
                    break
                except URLError:
                    if attempt == 29:
                        raise
                    time.sleep(1)
            route = "/api/v1"
            registered = request(origin, route + "/auth/register", "POST", origin=origin, payload={
                "email": "container@example.test", "password": PASSWORD,
                "firstName": "Test", "lastName": "Compose"})
            session = assert_response(registered,201)
            assert_response(request(origin, route + "/users/me", token=session["accessToken"]),200)
            cookie = registered[2]["Set-Cookie"].split(";")[0]
            assert_response(request(origin, route + "/auth/refresh", "POST", origin=origin, cookie=cookie),200)
            print("PASS: the Nginx container served the web build and proxied registration, protected access and cookie refresh", flush=True)
            ids = compose("ps", "-q", capture_output=True, text=True).stdout.split()
            subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}", *ids], check=True)
        except Exception:
            subprocess.run(command + ["-f", str(config), "logs", "--tail", "25", "gateway", "user-service", "web"],
                           cwd=ROOT, env=env, check=False)
            raise
        finally:
            compose("down", "-v", "--remove-orphans")


if __name__ == "__main__":
    main()
