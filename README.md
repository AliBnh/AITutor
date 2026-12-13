# AITutor

AITutor is a French-language maths practice platform for Tronc commun BIOF. Students study by chapter, submit written working, and receive feedback against a reviewed rubric.

## Start the full application

Install Git, GNU Make, Docker Engine and the Docker Compose plugin. Allow network access for the first image builds and retrieval-model downloads. Run the commands from the repository root.

1. Copy `.env.dev.example` to `.env.dev`. Fill in every blank value. Use a local MinIO username, a password of at least eight characters for MinIO, and separate random values for the database password, JWT key and internal key. Running `openssl rand -hex 32` separately for each secret produces suitable values. Keep the supplied localhost origin and development cookie setting.
2. Run `make dev-full`. This starts the application services, applies database migrations and runs the reviewed catalogue seed. A successful seed prints its validated course and exercise counts. The publication worker indexes exercises in the background.
3. Open [student registration](http://localhost:5173/inscription) and create a local account. From **Programme**, open **Les polynômes**, select **Exercices**, then **Réduire et comparer**. Enter the following working, one line per criterion, and click **Envoyer ma démarche**.

   ```text
   Critère 1: (x-2)(x+3)
   Critère 2: x^2+x-6
   ```

   The correction should show **Vérifié** and one point for each of these two criteria. The remaining criteria keep this example provisional.

4. Run `make stop-full` to stop the services and preserve the data volumes. Run `make dev-full` again to reuse the account and seed the same catalogue.

`make dev` remains available for the original infrastructure and authentication stack. The full application profile leaves the optional MinIO object store off. If you use it, run `COMPOSE_PROFILES=object-storage make dev-full` and use the same profile with `make stop-full`.

## Run the checks

Use JDK 21, Maven, Node.js at the version in `.node-version`, and Python 3.11. With Docker running, install the host dependencies once in the checkout:

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r apps/phase2/requirements.txt -r apps/phase2/practice-requirements.txt -r scripts/phase1-test-requirements.txt
npm ci --prefix apps/web
python -m playwright install --with-deps chromium firefox webkit
```

- `make check` builds the Java and web applications and runs Java verification, web lint and formatting, pipeline tests, and Python service tests. Pipeline tests that require an explicitly configured disposable database can skip.
- Run `make acceptance` after `make check`, with the virtual environment active. It runs the authentication journeys, provisions retrieval models, and exercises the catalogue and practice flows. It starts a real Kafka broker and grading worker for the browser correction check. The harness creates uniquely named Compose projects with their own databases and removes their containers and volumes on exit. Application logs are written to the temporary directory printed by the harness.
- `make test` retains the original Phase 1 acceptance and pipeline checks.
