"""Exercise Phase 2 through Spring Gateway and isolated real stores."""
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys
import time
from uuid import uuid4
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from phase1_acceptance import ROOT, PASSWORD, assert_response, port, request

SERVICE = ROOT / "apps/phase2"
GUIDANCE = (
    "Écrire P(x)=ax²+bx+c et identifier le terme constant.",
    "Utiliser les autres observations pour déterminer a et b.",
    "Vérifier les trois observations et que a est non nul.",
)


def configure_phase2(env, pg, qdrant):
    env["DATABASE_URL"] = f"postgresql://aitutor:{env['AITUTOR_DB_PASSWORD']}@127.0.0.1:{pg}/aitutor"
    env["QDRANT_URL"] = f"http://127.0.0.1:{qdrant}"
    for service in ("CURRICULUM", "CONTENT", "RAG", "PRACTICE"):
        env[f"AITUTOR_{service}_URL"] = f"http://127.0.0.1:{port()}"


def command(env, script, *args, timeout=180):
    subprocess.run([sys.executable, "-B", script, *args], cwd=SERVICE, env=env, check=True, timeout=timeout)


def drain(env):
    command(env, "index_worker.py", "--once", timeout=800)


def stop_process(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def start_grading_worker(stack, logs, env):
    stream = stack.enter_context((logs / "grading-worker.log").open("w", encoding="utf-8"))
    worker_env = dict(env, AITUTOR_KAFKA_BOOTSTRAP=f"127.0.0.1:{env['AITUTOR_TEST_KAFKA_PORT']}",
                      GROQ_API_KEY="")
    process = subprocess.Popen([sys.executable, "-B", "grading_worker.py"], cwd=SERVICE,
                               env=worker_env, stdout=stream, stderr=subprocess.STDOUT)
    stack.callback(stop_process, process)


def start_phase2(stack, logs, env):
    command(env, "seed.py")
    command(env, "seed.py")
    for service in ("curriculum", "content", "rag", "practice"):
        address = env[f"AITUTOR_{service.upper()}_URL"]
        stream = stack.enter_context((logs / (service + ".log")).open("w", encoding="utf-8"))
        process = subprocess.Popen([sys.executable, "-B", "-m", "uvicorn", service + ":app", "--host",
                                    "127.0.0.1", "--port", address.rsplit(":", 1)[1]],
                                   cwd=SERVICE, env=env, stdout=stream, stderr=subprocess.STDOUT)
        stack.callback(stop_process, process)
        for _ in range(45):
            if process.poll() is not None:
                raise RuntimeError(f"{service} exited unexpectedly")
            try:
                if request(address, "/openapi.json")[0] == 200:
                    break
            except (URLError, OSError):
                pass
            time.sleep(1)
        else:
            raise RuntimeError(f"{service} did not start")
    drain(env)


def account(email):
    return {"email": email, "password": PASSWORD, "firstName": "Lina", "lastName": "Test"}


def practice_checks(call, student, exercise, env, teacher):
    from sqlalchemy import create_engine, text
    catalogue = create_engine(env["DATABASE_URL"])
    with catalogue.begin() as db:
        for level, (kind, guidance) in enumerate(zip(
                ("CONCEPT_CLUE", "METHOD_HINT", "FIRST_STEP_START"), GUIDANCE, strict=True), 1):
            db.execute(text("""WITH h AS (
                INSERT INTO content.hints(hint_type,step_order,content_latex)
                VALUES (:kind,:level,:guidance) RETURNING id),
                e AS (SELECT id,version FROM content.exercises WHERE public_id=:exercise),
                linked AS (INSERT INTO content.exercise_hints(exercise_id,hint_id)
                    SELECT e.id,h.id FROM e,h RETURNING exercise_id,hint_id)
                INSERT INTO content.reviewed_hint_versions(exercise_id,hint_id,exercise_version)
                SELECT linked.exercise_id,linked.hint_id,e.version FROM linked,e"""),
                {"kind": kind, "level": level, "guidance": guidance, "exercise": exercise["id"]})
    catalogue.dispose()
    attempt = str(uuid4())
    body = {"attemptId": attempt, "exerciseId": exercise["id"], "exerciseVersion": exercise["version"],
            "steps": [{"lineNumber": 1, "workingLatex": "P(x)=ax^2+bx+c"}]}
    reveal = f"/submissions/{attempt}/solution"
    hints_url = f"/exercises/{exercise['id']}/hints/next"
    hint_request = {"attemptId": attempt, "exerciseVersion": exercise["version"], "expectedLevel": 0}
    assert_response(call(hints_url, "POST", token=student, payload={**hint_request, "expectedLevel": 2}), 409)
    with ThreadPoolExecutor(max_workers=2) as pool:
        retries = [pool.submit(call, hints_url, "POST", token=student, payload=hint_request) for _ in range(2)]
        outcomes = [retry.result() for retry in retries]
    assert any(status == 200 for status, _, _ in outcomes)
    assert all(status == 409 or (status == 200 and payload["level"] == 1)
               for status, payload, _ in outcomes)
    for level in range(3):
        args = {**hint_request, "expectedLevel": level}
        hint = assert_response(call(hints_url, "POST", token=student, payload=args), 200)
        assert hint == {"level": level + 1, "hintLatex": GUIDANCE[level]}
        assert assert_response(call(hints_url, "POST", token=student, payload=args), 200) == hint
    assert_response(call(hints_url, "POST", token=student, payload={**hint_request, "expectedLevel": 3}), 409)
    assert_response(call(reveal, token=student), 404)
    assert_response(call("/submissions", "POST", token=student, payload={**body, "steps": []}), 422)
    first = assert_response(call("/submissions", "POST", token=student, payload=body), 202)
    assert first["submissionId"] == attempt
    assert assert_response(call("/submissions", "POST", token=student, payload=body), 202) == first
    assert_response(call("/submissions/surrender", "POST", token=student, payload=body), 409)
    assert assert_response(call(reveal, token=student), 200)["solutionLatex"]
    other = assert_response(call("/auth/register", "POST", payload=account("phase3-other@example.test")),
                            201)["accessToken"]
    assert_response(call(reveal, token=other), 404)
    feedback = f"/submissions/{attempt}/feedback"
    review = f"/submissions/{attempt}/review"
    assert_response(call(feedback, token=other), 404)
    assert_response(call(review, token=student), 403)

    def deliver(operation, revision, target=attempt):
        source = ("import sys; from uuid import UUID; from common import engine; "
                  f"from grading_worker import {operation}\n"
                  f"with engine().begin() as db: {operation}(db, UUID(sys.argv[1]), int(sys.argv[2]))")
        command(env, "-c", source, target, str(revision))

    deliver("evaluate", 1)
    flagged = assert_response(call(feedback, token=student), 200)
    assert flagged["status"] == "FLAGGED" and flagged["criteria"]
    change = {"requestId": str(uuid4()), "expectedRevision": 1,
              "steps": [{"lineNumber": 1, "workingLatex": "Explication complémentaire."}]}
    assert_response(call(f"/submissions/{attempt}/clarifications", "POST", token=student, payload=change), 202)
    assert_response(call(f"/submissions/{attempt}/clarifications", "POST", token=student, payload=change), 202)
    deliver("evaluate", 1)
    assert assert_response(call(feedback, token=student), 200)["status"] == "SUBMITTED"
    deliver("evaluate", 2)
    context = assert_response(call(review, token=teacher), 200)
    assert context["revision"] == 2 and context["steps"] == change["steps"]
    marks = [{"stepNumber": step["stepNumber"], "score": "0", "evidenceLines": [],
              "justification": "Aucun élément de démonstration ne satisfait ce critère."}
             for step in context["criteria"]]
    assert_response(call(review, "POST", token=teacher, payload={"expectedRevision": 1, "marks": marks}), 409)
    assert_response(call(review, "POST", token=teacher, payload={"expectedRevision": 2, "marks": marks}), 200)
    assert assert_response(call(feedback, token=student), 200)["status"] == "GRADED"
    deliver("apply_finalization", 2)
    deliver("apply_finalization", 2)
    catalogue = create_engine(env["DATABASE_URL"])
    with catalogue.connect() as db:
        progress = db.execute(text("""SELECT p.attempts_count,p.finalized_count
            FROM progress.submissions s JOIN progress.submission_skills ss ON ss.submission_id=s.id
            JOIN progress.student_skill_progress p ON p.student_user_id=s.student_user_id AND p.skill_id=ss.skill_id
            WHERE s.public_id=:attempt"""), {"attempt": attempt}).all()
        assert progress and all(tuple(row) == (1, 1) for row in progress)
    catalogue.dispose()
    geometry = assert_response(call("/content/exercises?skill=CH14_SPACE_GEOMETRY", token=student), 200)
    plane = next(item for item in geometry["items"] if item["title"] == "Déterminer un plan")
    valid_proof = [
        "Critère 1: {C,B,A} ∈ Q; {B,A,C} ∈ P",
        "Critère 2: C notin (AB); B != A; nonalignes(A,B,C)",
        "Critère 3: Q = P; plan_unique(A,B,C)",
    ]
    for evidence, expected in [(valid_proof, "GRADED"), ([valid_proof[-1]], "FLAGGED")]:
        geometry_id = str(uuid4())
        assert_response(call("/submissions", "POST", token=student, payload={
            "attemptId": geometry_id, "exerciseId": plane["id"], "exerciseVersion": plane["version"],
            "steps": [{"lineNumber": i, "workingLatex": line} for i, line in enumerate(evidence, 1)],
        }), 202)
        deliver("evaluate", 1, geometry_id)
        result = assert_response(call(f"/submissions/{geometry_id}/feedback", token=student), 200)
        assert result["status"] == expected
        assert result["totalScore"] == (3 if expected == "GRADED" else 0)
    projection = assert_response(call("/content/exercises?skill=CH4_PROJECTION", token=student), 200)
    minimum = next(item for item in projection["items"] if item["title"] == "Projection et distance minimale")
    minimum_id = str(uuid4())
    evidence = [
        "Critère 1: [2,0]",
        "Critère 2: P≠H; rectangle(MHP,H); MP²=HP²+25",
        "Critère 3: MP>5; HP²>0; P≠H",
        "Critère 4: MH=5; MP=MH; P=H; minimum_unique(H)",
    ]
    assert_response(call("/submissions", "POST", token=student, payload={
        "attemptId": minimum_id, "exerciseId": minimum["id"], "exerciseVersion": minimum["version"],
        "steps": [{"lineNumber": i, "workingLatex": line} for i, line in enumerate(evidence, 1)],
    }), 202)
    deliver("evaluate", 1, minimum_id)
    result = assert_response(call(f"/submissions/{minimum_id}/feedback", token=student), 200)
    assert result["status"] == "GRADED" and result["totalScore"] == 4
    distance = next(item for item in projection["items"] if item["title"] == "Rapport et distance")
    working_id = str(uuid4())
    working = [
        "AM / AB = 3/12.",
        "La projection parallèle conserve les rapports sur un segment.",
        "Donc A′M′ = 8/4 cm.",
        "Ainsi M′B′ = 8-2 cm.",
    ]
    assert_response(call("/submissions", "POST", token=student, payload={
        "attemptId": working_id, "exerciseId": distance["id"], "exerciseVersion": distance["version"],
        "steps": [{"lineNumber": i, "workingLatex": line} for i, line in enumerate(working, 1)],
    }), 202)
    deliver("evaluate", 1, working_id)
    result = assert_response(call(f"/submissions/{working_id}/feedback", token=student), 200)
    assert result["status"] == "GRADED" and result["totalScore"] == 4
    assert [criterion["evidenceLines"] for criterion in result["criteria"]] == [[1], [2], [3], [4]]
    statistics = assert_response(call("/content/exercises?skill=CH15_STATISTICS", token=student), 200)
    average = next(item for item in statistics["items"] if item["title"] == "Moyenne pondérée")
    stats_id = str(uuid4())
    working = ["Effectif total = 3+5+2", "Les produits = (24;60;32)",
               "La somme des produits vaut 116", "La moyenne est de 11,6"]
    assert_response(call("/submissions", "POST", token=student, payload={
        "attemptId": stats_id, "exerciseId": average["id"], "exerciseVersion": average["version"],
        "steps": [{"lineNumber": i, "workingLatex": line} for i, line in enumerate(working, 1)],
    }), 202)
    deliver("evaluate", 1, stats_id)
    result = assert_response(call(f"/submissions/{stats_id}/feedback", token=student), 200)
    assert result["status"] == "GRADED" and result["totalScore"] == 4
    assert [criterion["evidenceLines"] for criterion in result["criteria"]] == [[1], [2], [3], [4]]
    second = str(uuid4())
    surrendered = assert_response(call("/submissions/surrender", "POST", token=student,
                                       payload={**body, "attemptId": second, "steps": []}), 200)
    assert surrendered["status"] == "SURRENDERED"
    assert assert_response(call(f"/submissions/{second}/solution", token=student), 200)["solutionLatex"]
    race = {**body, "attemptId": str(uuid4())}
    with ThreadPoolExecutor(max_workers=2) as pool:
        competing = [pool.submit(call, path, "POST", token=student, payload=race)
                     for path in ("/submissions", "/submissions/surrender")]
        statuses = sorted(result.result()[0] for result in competing)
    assert statuses in ([200, 409], [202, 409]), statuses
    print("PASS: progressive hint replay, durable submission, terminal race, ownership and surrender", flush=True)


def exercise(version, b):
    return {"version": version, "title": "Polynôme défini par trois valeurs",
            "statementLatex": "Déterminer P de degré 2 tel que P(0)=2 et P(1)=4 et P(-1)=6.",
            "solutionLatex": "Poser P(x)=ax²+bx+c. Résoudre le système obtenu avec les trois observations. "
                             f"On trouve a=3, b={b}, c=2. Vérifier ces coefficients dans les trois équations.",
            "difficulty": "INTERMEDIATE", "skills": ["CH7_POLYNOMIALS"], "totalPoints": "3",
            "criteria": [{"points": "1", "guidance": guide} for guide in GUIDANCE],
            "quadratic": {"observations": [["0","2"],["1","4"],["-1","6"]], "coefficients": ["3",b,"2"]}}


def ask(env, query, skill=None, authenticated=True, **options):
    headers = {"Content-Type": "application/json"}
    if authenticated:
        headers["X-AITutor-Internal"] = env["AITUTOR_INTERNAL_KEY"]
    body = json.dumps({"query":query, "filters":{"skill_code":skill}, **options}).encode()
    try:
        answer = urlopen(Request(env["AITUTOR_RAG_URL"] + "/internal/rag/retrieve",
                                 headers=headers, data=body, method="POST"), timeout=160)
    except HTTPError as error:
        answer = error
    with answer:
        return answer.status, json.load(answer), answer.headers


def phase2_checks(env, admin_email, origin, gateway, reset_limit, start_grader, *, browser=False):
    def call(path, method="GET", **kwargs):
        return request(gateway, "/api/v1" + path, method, **kwargs)
    student_email = "phase2-student@example.test"
    teacher_email = "phase2-professor@example.test"
    student = assert_response(call("/auth/register", "POST", payload=account(student_email)), 201)["accessToken"]
    def login(email):
        return assert_response(call("/auth/login", "POST", payload={"email":email,"password":PASSWORD}), 200)["accessToken"]
    admin = login(admin_email)
    assert_response(call("/admin/users", "POST", token=admin,
                         payload={**account(teacher_email), "roles":["PROFESSOR"]}), 201)
    teacher = login(teacher_email)
    browser_email = "phase2-browser@example.test"
    if browser:
        assert_response(call("/auth/register", "POST", payload=account(browser_email)), 201)
    practice_student = assert_response(call("/auth/register", "POST",
        payload=account("phase3-practice@example.test")), 201)["accessToken"]
    catalogue = assert_response(call("/content/exercises", token=practice_student), 200)
    practice_checks(call, practice_student, catalogue["items"][0], env, teacher)
    reset_limit()
    chapters = assert_response(call("/curriculum/chapters", token=student), 200)
    assert [row["orderIndex"] for row in chapters] == list(range(1,16))
    assert_response(call("/curriculum/chapters"), 401)
    references = {}
    for chapter in chapters:
        skill, = chapter["skills"]
        summary = assert_response(call(f"/curriculum/skills/{skill['id']}/summary", token=student), 200)
        assert len(summary["conceptSummaryLatex"]) > 50
        assert summary["lessonSections"] and all(len(section["body"]) > 100 for section in summary["lessonSections"])
        page = assert_response(call(f"/content/exercises?skill={skill['code']}", token=student), 200)
        assert len(page["items"]) == 10 and not page["hasMore"]
        assert all(set(row) == {"id", "title", "version", "difficulty", "statementLatex"} for row in page["items"])
        references[chapter["orderIndex"]] = (skill["code"], {row["title"]: row["id"] for row in page["items"]})
    seven, eight = [chapters[index]["skills"][0]["id"] for index in (6,7)]
    out_of_program = assert_response(call("/tutor/concept", "POST", token=student,
        payload={"skillId": seven, "question": "Calculer une intégrale de Riemann"}), 422)
    assert out_of_program["error"] == "out_of_program"
    withheld = assert_response(call("/tutor/concept", "POST", token=student,
        payload={"skillId": seven, "question": "Contacter student@example.test"}), 422)
    assert withheld["error"] == "context_withheld"
    concept = assert_response(call("/tutor/concept", "POST", token=student,
        payload={"skillId": seven, "question": "Déterminer les coefficients d’un polynôme du second degré"}), 200)
    assert len(concept["conceptLatex"]) > 50
    numbered_skill = chapters[0]["skills"][0]["id"]
    natural = assert_response(call("/tutor/concept", "POST", token=student,
        payload={"skillId": numbered_skill, "question": "c est quoi ensemble n"}), 200)
    assert "entiers naturels" in natural["conceptLatex"] and "0, 1, 2, 3" in natural["conceptLatex"]
    first = references[1][1]["Classer des nombres"]
    numbered_rubric = assert_response(call(f"/content/exercises/{first}/rubric", token=student), 200)
    assert [part["description"] for part in numbered_rubric["steps"]] == [
        "Classer 0", "Classer −7", "Classer 0,125", "Classer 2/3"]
    chapter = chapters[6]["id"]
    page = assert_response(call("/content/exercises?skill=CH7_POLYNOMIALS&limit=1", token=student), 200)
    sample = page["items"][0]["id"]
    assert page["hasMore"]
    anchored = assert_response(ask(env, "Étudier cet exercice", "CH7_POLYNOMIALS",
                                   mode="lexical", anchor=sample), 200)
    assert anchored["items"][0]["id"] == sample
    refused = assert_response(ask(env, "Étudier cet exercice", "CH6_LINE_PLANE",
                                  mode="lexical", anchor=sample), 200)
    assert refused == {"status": "INSUFFICIENT_CONTEXT", "items": []}
    rubric = assert_response(call(f"/content/exercises/{sample}/rubric", token=student), 200)
    assert all(set(step) == {"stepNumber", "allocatedPoints", "description"} for step in rubric["steps"])
    assert sum(item["allocatedPoints"] for item in rubric["steps"]) == rubric["totalPoints"]
    for token in (student, admin):
        assert_response(call(f"/admin/skills/{seven}", "PATCH", token=token, payload={"version":0,"inProgram":False}), 403)
    for first, second in [(seven,eight),(eight,seven)]:
        assert_response(call(f"/admin/skills/{first}/prerequisites", "POST", token=teacher,
                             payload={"version":0,"prerequisiteId":second}), 200)
    graph = assert_response(call(f"/curriculum/skills/{seven}/prerequisites", token=student), 200)
    assert any(set(group) == {seven,eight} for group in graph["components"])
    def scope(version, visible, status):
        return assert_response(call(f"/admin/skills/{seven}", "PATCH", token=teacher,
                                    payload={"version":version,"inProgram":visible}), status)
    scope(0, False, 409)
    scope(1, False, 200)
    assert assert_response(call(f"/curriculum/chapters/{chapter}/skills", token=student), 200) == []
    assert not assert_response(call(f"/curriculum/chapters/{chapter}/skills?filter=all", token=student), 200)[0]["inProgram"]
    assert_response(call(f"/content/exercises/{sample}", token=student), 404)
    scope(2, True, 200)
    print("PASS: full-year catalogue, safe DTOs, permissions, cycles and scope", flush=True)
    wrong = assert_response(call("/admin/exercises", "POST", token=teacher, payload=exercise(0,"1")), 201)
    assert wrong["validation"] == "FAIL"
    key = wrong["id"]
    assert_response(call(f"/content/exercises/{key}", token=student), 404)
    assert_response(call(f"/content/exercises/{key}/rubric", token=student), 404)
    unknown = exercise(0,"-1")
    unknown.pop("quadratic")
    provisional = assert_response(call("/admin/exercises", "POST", token=teacher, payload=unknown), 201)
    assert provisional["validation"] == "INCONCLUSIVE"
    assert_response(call(f"/content/exercises/{provisional['id']}", token=student), 404)
    with ThreadPoolExecutor(max_workers=2) as pool:
        edits = list(pool.map(lambda _: call(f"/admin/exercises/{key}", "PUT", token=teacher,
                                            payload=exercise(1,"-1")), range(2)))
    assert sorted(edit[0] for edit in edits) == [200,409], edits
    assert assert_response(call(f"/content/exercises/{key}", token=student), 200)["version"] == 2
    drain(env)
    query = "polynôme défini par trois valeurs P(0)=2, P(1)=4 et P(-1)=6"
    assert_response(ask(env,query,authenticated=False),401)
    match = assert_response(ask(env,query,"CH7_POLYNOMIALS"),200)
    assert any(item["id"] == key and item["version"] == 2 for item in match["items"]), match
    for query_text, status in (
        ("calculer une intégrale de Riemann","OUT_OF_PROGRAM"),
        ("trouver les nombres complexes","OUT_OF_PROGRAM"),
        ("date de lancement du satellite Sputnik","INSUFFICIENT_CONTEXT"),
        ("population de Madagascar en 1909","INSUFFICIENT_CONTEXT"),
    ):
        assert assert_response(ask(env,query_text),200) == {"status":status,"items":[]}, query_text
    assert_response(call(f"/admin/exercises/{key}?version=2","DELETE",token=teacher),204)
    assert_response(call(f"/content/exercises/{key}",token=student),404)
    assert key not in {item["id"] for item in assert_response(ask(env,query,"CH7_POLYNOMIALS"),200)["items"]}
    drain(env)
    drain(env)
    print("PASS: publication, concurrent correction, hybrid retrieval, withdrawal and replay", flush=True)
    cohort = json.loads((ROOT / "scripts/phase2_retrieval_cases.json").read_text(encoding="utf-8"))
    missed = []
    for chapter_number, title, text in cohort:
        code, ids = references[chapter_number]
        expected = ids[title]
        result = assert_response(ask(env, text, code), 200)
        if expected not in {item["id"] for item in result["items"]}:
            missed.append(chapter_number)
    assert len(missed) <= 3, missed
    print(f"PASS: chapter-stratified retrieval recall@5 {len(cohort)-len(missed)}/{len(cohort)}; misses {missed}", flush=True)
    if browser:
        start_grader()
        browser_check(origin, gateway, reset_limit, student_email, admin_email, teacher_email, env, browser_email)


def browser_check(origin, gateway, reset_limit, email, admin_email, teacher_email, env, grading_email):
    from phase1_browser import serve
    from playwright.sync_api import expect, sync_playwright
    reset_limit()
    with serve(ROOT / "apps/web/dist", gateway, origin), sync_playwright() as pw:
        with pw.chromium.launch() as browser:
            page = browser.new_page(viewport={"width":390,"height":844})
            page.goto(origin + "/connexion")
            page.get_by_label("Adresse e-mail").fill(email)
            page.get_by_label("Mot de passe").fill(PASSWORD)
            page.get_by_role("button", name="Se connecter").click()
            page.get_by_role("link", name="Consulter le programme").click()
            expect(page.locator("section.chapter")).to_have_count(15)
            poly = page.locator("section.chapter").nth(6)
            poly.get_by_role("link", name="Cours", exact=True).click()
            expect(page.locator(".math-content").first).to_be_visible()
            page.get_by_role("button", name="Prérequis", exact=True).click()
            expect(page.get_by_label("Graphe des prérequis")).to_be_visible()
            page.get_by_role("button", name="Exercices", exact=True).click()
            expect(page.locator(".catalogue li")).to_have_count(10)
            page.get_by_role("link", name="Réduire et comparer", exact=False).click()
            expect(page.get_by_role("heading", name="Barème")).to_be_visible()
            expect(page.get_by_text("Total :", exact=False)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth") == 390
            submit = page.get_by_role("button", name="Envoyer ma démarche")
            expect(submit).to_be_disabled()
            expect(page.get_by_role("button", name="Voir le corrigé")).to_have_count(0)
            working = page.get_by_label("Votre démarche (une étape par ligne)")
            page.get_by_role("toolbar", name="Clavier mathématique").get_by_role("button", name="Fraction").click()
            expect(working).to_have_value("⁄")
            working.fill("P(x)=ax^2+bx+c\nP(0)=c")
            expect(page.get_by_label("Aperçu de la démarche").locator("li")).to_have_count(2)
            submit.click()
            expect(page.get_by_text("Votre démarche est enregistrée.")).to_be_visible()
            page.get_by_role("button", name="Voir le corrigé").click()
            expect(page.get_by_label("Corrigé")).to_be_visible()
            feedback_link = page.get_by_role("link", name="Ouvrir la correction séparément")
            attempt = feedback_link.get_attribute("href").rsplit("/", 1)[1]
            command(env, "-c", "import sys; from uuid import UUID; from common import engine; "
                    "from grading_worker import evaluate\n"
                    "with engine().begin() as db: evaluate(db, UUID(sys.argv[1]), 1)", attempt)
            feedback_link.click()
            expect(page.get_by_text("Résultat provisoire", exact=False)).to_be_visible()
            expect(page.get_by_label("Démarche clarifiée")).to_have_value("P(x)=ax^2+bx+c\nP(0)=c")
            page.get_by_role("button", name="Comparer avec le corrigé sans note").click()
            expect(page.get_by_label("Auto-vérification")).to_contain_text("Votre résultat reste provisoire.")
            expect(page.get_by_label("Auto-vérification").locator(".math-content")).to_be_visible()
            expect(page.get_by_text("Note finale", exact=False)).to_have_count(0)
            page.go_back()
            page.reload()
            page.get_by_role("button", name="Abandonner", exact=True).click()
            page.get_by_role("button", name="Confirmer l’abandon").click()
            expect(page.get_by_text("Tentative abandonnée.")).to_be_visible()
            graded_page = browser.new_page(viewport={"width":390,"height":844})
            graded_page.goto(origin + "/connexion")
            graded_page.get_by_label("Adresse e-mail").fill(grading_email)
            graded_page.get_by_label("Mot de passe").fill(PASSWORD)
            graded_page.get_by_role("button", name="Se connecter").click()
            graded_page.get_by_role("link", name="Consulter le programme").click()
            expect(graded_page.locator("section.chapter")).to_have_count(15)
            graded_poly = graded_page.locator("section.chapter").nth(6)
            graded_poly.get_by_role("link", name="Cours", exact=True).click()
            graded_page.get_by_role("button", name="Exercices", exact=True).click()
            graded_page.get_by_role("link", name="Réduire et comparer", exact=False).click()
            graded_page.get_by_label("Votre démarche (une étape par ligne)").fill(
                "Critère 1: (x-2)(x+3)\nCritère 2: x^2+x-6")
            graded_page.get_by_role("button", name="Envoyer ma démarche").click()
            graded_correction = graded_page.get_by_role("region", name="Correction", exact=True)
            expect(graded_correction.get_by_text("Critère 1 · 1/1 · Vérifié")).to_be_visible(timeout=90000)
            expect(graded_correction.get_by_text("Critère 2 · 1/1 · Vérifié")).to_be_visible()
            graded_page.close()

            page.goto(origin + "/gestion")
            expect(page.get_by_text("Ce compte n’a pas accès à la gestion.")).to_be_visible()
            for account_email, expected_option in (
                (admin_email, "Créer un compte"),
                (teacher_email, "Créer un chapitre"),
            ):
                reset_limit()
                page = browser.new_page(viewport={"width": 1024, "height": 768})
                page.goto(origin + "/connexion")
                page.get_by_label("Adresse e-mail").fill(account_email)
                page.get_by_label("Mot de passe").fill(PASSWORD)
                page.get_by_role("button", name="Se connecter").click()
                page.get_by_role("link", name="Gestion").click()
                expect(page.get_by_label("Opération").locator("option").first).to_have_text(expected_option)
                page.close()
    reset_limit()
    print("PASS: French browser course, graph, workspace, Kafka-backed criterion feedback, solution reveal and surrender", flush=True)
