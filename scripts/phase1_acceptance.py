"""Isolated Phase 1 acceptance. Run from the repository with built Maven jars."""
import concurrent.futures
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "Acceptance-only-123"


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def request(base, path, method="GET", *, payload=None, token=None, cookie=None, origin=None):
    headers = {"Accept": "application/json"}
    body = None
    if payload is not None:
        body = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if cookie:
        headers["Cookie"] = cookie
    if origin:
        headers["Origin"] = origin
    try:
        response = urlopen(Request(base + path, body, headers, method=method), timeout=12)
    except HTTPError as error:
        response = error
    with response:
        data = response.read()
        return response.status, json.loads(data) if data else {}, response.headers


def wait_http(base, process):
    for attempt in range(90):
        if process.poll() is not None:
            raise RuntimeError(f"Application exited {process.returncode}")
        try:
            if request(base, "/actuator/health")[0] == 200:
                return
        except (URLError, OSError):
            pass
        time.sleep(1)
    raise RuntimeError("Application health timed out")


def java_binary():
    if os.name != "nt":
        return "java"
    settings = subprocess.run(["java", "-XshowSettings:properties", "-version"],
                              capture_output=True, text=True, check=True).stderr
    home = re.search(r"(?m)^\s*java\.home\s*=\s*(.+)$", settings)
    if not home:
        raise RuntimeError("Cannot locate the Java runtime")
    return str(Path(home[1].strip()) / "bin" / "java.exe")


def start(stack, logs, name, env, java):
    jar = ROOT / "apps" / name / "target" / f"{name}-0.1.0-SNAPSHOT.jar"
    output = stack.enter_context((logs / f"{name}.log").open("w", encoding="utf-8"))
    process = subprocess.Popen([java, "-Xmx256m", "-jar", str(jar)], cwd=ROOT,
                               env=env, stdout=output, stderr=subprocess.STDOUT)
    def stop():
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    stack.callback(stop)
    return process


def assert_response(response, status):
    assert response[0] == status, (response[0], status, response[1])
    return response[1]


def fixtures(admin_email, origin, gateway, reset_limit):
    api = "/api/v1"
    user = {"email": "student@example.test", "password": PASSWORD,
            "firstName": "Nora", "lastName": "Test"}
    call = lambda path, *args, **kwargs: request(gateway, api + path, *args, **kwargs)
    assert_response(call("/users/me"), 401)
    assert_response(call("/auth/register", "POST", payload={**user, "roles": ["ADMIN"]}), 400)
    result = call("/auth/register", "POST", payload=user, origin=origin)
    session = assert_response(result, 201)
    assert session["user"]["roles"] == ["STUDENT"]
    assert set(session["user"]) == {"id", "firstName", "lastName", "roles"}
    assert result[2]["X-Request-ID"] and "HttpOnly" in result[2]["Set-Cookie"]
    assert result[2]["Access-Control-Allow-Origin"] == origin
    cookie = result[2]["Set-Cookie"].split(";")[0]
    access = session["accessToken"]
    uid = session["user"]["id"]
    assert_response(call("/auth/register", "POST", payload=user), 409)
    assert_response(call("/auth/register", "POST", payload={**user, "password": "short"}), 422)
    assert_response(call("/auth/login", "POST", payload={"email": user["email"], "password": "wrong"}), 401)
    assert_response(call("/admin/users", "POST", token=access, payload={**user, "roles": ["ADMIN"]}), 403)
    assert_response(call("/auth/refresh", "POST", cookie=cookie, origin="https://outside.example"), 403)
    cut = access.rfind(".") + 1
    tampered = access[:cut] + ("A" if access[cut] != "A" else "B") + access[cut + 1:]
    assert_response(call("/users/me", token=tampered), 401)
    reset_limit()

    def rotate():
        return call("/auth/refresh", "POST", cookie=cookie, origin=origin)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: rotate(), range(2)))
    assert sorted(row[0] for row in results) == [200, 401]
    new_cookie = next(row[2]["Set-Cookie"].split(";")[0] for row in results if row[0] == 200)
    assert_response(call("/auth/refresh", "POST", cookie=new_cookie, origin=origin), 401)

    admin = assert_response(call("/auth/login", "POST",
        payload={"email": admin_email, "password": PASSWORD}), 200)
    admin_access = admin["accessToken"]
    assert admin["user"]["roles"] == ["ADMIN"]
    professor = assert_response(call("/admin/users", "POST", token=admin_access, payload={
        **user, "email": "professor@example.test", "roles": ["PROFESSOR"]}), 201)
    assert professor["roles"] == ["PROFESSOR"]
    assert_response(call(f"/admin/users/{uid}/suspension", "PUT", token=admin_access,
                         payload={"suspended": True, "reason": "Acceptance test"}), 204)
    assert_response(call("/users/me", token=access), 403)
    assert_response(call("/auth/login", "POST", payload={"email": user["email"], "password": PASSWORD}), 403)
    assert_response(call(f"/admin/users/{uid}/suspension", "PUT", token=admin_access,
                         payload={"suspended": False, "reason": "Acceptance test completed"}), 204)
    assert_response(call("/users/me", token=access), 401)
    assert_response(call(f"/admin/users/{uid}/roles", "PUT", token=admin_access,
                         payload={"roles": ["STUDENT", "PROFESSOR"]}), 204)
    login = call("/auth/login", "POST", payload={"email": user["email"], "password": PASSWORD})
    current = assert_response(login, 200)
    assert current["user"]["roles"] == ["PROFESSOR", "STUDENT"]
    logout_cookie = login[2]["Set-Cookie"].split(";")[0]
    assert_response(call("/auth/logout", "POST", cookie=logout_cookie, origin=origin), 204)
    assert_response(call("/auth/refresh", "POST", cookie=logout_cookie, origin=origin), 401)
    assert_response(call("/users/me", "DELETE", token=current["accessToken"]), 204)
    assert_response(call("/users/me", token=current["accessToken"]), 401)
    assert_response(call("/auth/login", "POST", payload={"email": user["email"], "password": PASSWORD}), 401)
    reset_limit()
    assert_response(call("/users/me", "DELETE", token=admin_access), 409)
    second_admin = "second-admin@example.test"
    assert_response(call("/admin/users", "POST", token=admin_access, payload={
        **user, "email": second_admin, "roles": ["ADMIN"]}), 201)
    temporary_admin = assert_response(call("/auth/login", "POST",
        payload={"email": second_admin, "password": PASSWORD}), 200)
    assert_response(call("/users/me", "DELETE", token=temporary_admin["accessToken"]), 204)
    reset_limit()
    throttled = [call("/auth/refresh", "POST", origin=origin)[0] for _ in range(12)]
    assert 429 in throttled and throttled[0] == 401, throttled
    reset_limit()
    print("PASS: registration, roles, rotation/replay, suspension, logout, anonymization, token signature and throttling", flush=True)


def main():
    java = java_binary()
    project = f"aitutor-phase1-{uuid4().hex[:8]}"
    compose = ["docker", "compose", "-p", project, "-f", str(ROOT / "infra/docker/docker-compose.test.yml")]
    logs = Path(tempfile.mkdtemp(prefix=project + "-"))
    env = dict(os.environ, AITUTOR_DB_PASSWORD=secrets.token_hex(24))
    phase2 = "--phase2" in sys.argv
    if phase2:
        env["COMPOSE_PROFILES"] = "phase2"
    def docker(*args, **kwargs):
        return subprocess.run(compose + list(args), cwd=ROOT, env=env, check=True, **kwargs)
    def external_port(service, internal):
        return docker("port", service, internal, capture_output=True, text=True).stdout.strip().rsplit(":", 1)[1]
    def reset_limit():
        docker(
            "exec", "-T", "redis", "redis-cli", "DEL", "gateway:limit:ip:127.0.0.1", capture_output=True)
    try:
        docker("up", "-d", "--wait")
        pg, redis = external_port("postgres", "5432"), external_port("redis", "6379")
        user_port, gateway_port, web_port = port(), port(), port()
        user, gateway, origin = [f"http://127.0.0.1:{p}" for p in (user_port, gateway_port, web_port)]
        env.update(AITUTOR_DB_JDBC=f"jdbc:postgresql://127.0.0.1:{pg}/aitutor", AITUTOR_DB_USER="aitutor",
                   AITUTOR_REDIS_URL=f"redis://127.0.0.1:{redis}", AITUTOR_JWT_KEY=secrets.token_hex(32),
                   AITUTOR_INTERNAL_KEY=secrets.token_hex(32), AITUTOR_WEB_ORIGIN=origin,
                   AITUTOR_SECURE_COOKIE="false", USER_PORT=str(user_port), GATEWAY_PORT=str(gateway_port),
                   AITUTOR_USER_URL=user)
        if phase2:
            from phase2_acceptance import configure_phase2
            configure_phase2(env, pg, external_port("qdrant", "6333"))
        admin_address = "bootstrap@example.test"
        bootstrap = dict(env, AITUTOR_BOOTSTRAP_EMAIL=admin_address, AITUTOR_BOOTSTRAP_PASSWORD=PASSWORD)
        jar = ROOT / "apps/user-service/target/user-service-0.1.0-SNAPSHOT.jar"
        with (logs / "bootstrap.log").open("w", encoding="utf-8") as output:
            subprocess.run([java, "-Xmx256m", "-jar", str(jar), "--spring.main.web-application-type=none",
                            "--spring.flyway.target=6"], cwd=ROOT, env=env, stdout=output,
                            stderr=subprocess.STDOUT, check=True, timeout=90)
            docker("exec", "-T", "postgres", "psql", "-U", "aitutor", "-v", "ON_ERROR_STOP=1", "-c",
                   "INSERT INTO users.users(email,password_hash,role) "
                   "VALUES ('legacy@example.test','unused-test-credential','PROFESSOR')", capture_output=True)
            subprocess.run([java, "-Xmx256m", "-jar", str(jar), "--spring.main.web-application-type=none",
                            "--aitutor.bootstrap=true"], cwd=ROOT, env=bootstrap, stdout=output,
                            stderr=subprocess.STDOUT, check=True, timeout=90)
        migration_rows = docker("exec", "-T", "postgres", "psql", "-U", "aitutor", "-Atc",
            "SELECT string_agg(version, ',' ORDER BY installed_rank) FROM flyway_schema_history WHERE success",
            capture_output=True, text=True).stdout.strip()
        expected_versions = sorted(int(path.name.split("__", 1)[0][1:])
                                   for path in (ROOT / "infra/migrations").glob("V*.sql"))
        assert migration_rows == ",".join(map(str, expected_versions)), migration_rows
        legacy_role = docker("exec", "-T", "postgres", "psql", "-U", "aitutor", "-Atc",
            "SELECT r.role FROM users.account_roles r JOIN users.users u ON u.id=r.user_id "
            "WHERE u.email='legacy@example.test'", capture_output=True, text=True).stdout.strip()
        assert legacy_role == "PROFESSOR", legacy_role
        print(f"PASS: PostgreSQL migrated through V{expected_versions[-1]}, preserved legacy grants and bootstrapped the Admin", flush=True)
        with ExitStack() as stack:
            wait_http(user, start(stack, logs, "user-service", env, java))
            if phase2:
                from phase2_acceptance import start_phase2
                start_phase2(stack, logs, env)
            wait_http(gateway, start(stack, logs, "api-gateway", env, java))
            if phase2:
                from phase2_acceptance import phase2_checks, start_grading_worker

                def start_grader():
                    env["AITUTOR_TEST_KAFKA_PORT"] = str(port())
                    docker("up", "-d", "--wait", "kafka")
                    start_grading_worker(stack, logs, env)

                phase2_checks(env, admin_address, origin, gateway, reset_limit,
                              start_grader, browser="--browser" in sys.argv)
            else:
                fixtures(admin_address, origin, gateway, reset_limit)
            if "--browser" in sys.argv:
                from phase1_browser import browser_checks
                browser_checks(ROOT, gateway, origin, reset_limit)
            admin = assert_response(request(gateway, "/api/v1/auth/login", "POST",
                payload={"email": admin_address, "password": PASSWORD}), 200)
            docker("stop","redis")
            assert_response(request(gateway, "/api/v1/users/me", token=admin["accessToken"]), 503)
            print("PASS: protected access fails closed when Redis is unavailable", flush=True)
            docker("start","redis")
            time.sleep(2)
            docker("stop","postgres")
            assert_response(request(gateway, "/api/v1/users/me", token=admin["accessToken"]), 503)
            print("PASS: protected access fails closed when PostgreSQL is unavailable", flush=True)
    finally:
        docker("--profile", "*", "down", "-v", "--remove-orphans")
        print(f"Acceptance logs: {logs}", flush=True)


if __name__ == "__main__":
    main()

