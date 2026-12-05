# Phase 3 practice and tutoring

The French exercise page captures ordered LaTeX working, offers three progressive hints, and records submission or explicit surrender. A student can read the pinned worked solution only through an owned, closed attempt on eligible content. Acceptance writes the attempt, original lines, and linked skills in one transaction. Phase 4 owns grading dispatch and feedback.

The practice service uses the existing identity check. The caller supplies an attempt UUID as its terminal request identity. A retry must carry the same exercise version, action, and normalized working. Concurrent terminal requests for that UUID are serialized in PostgreSQL. Hint state is separate, versioned, scoped to the student and attempt, and expires after 24 hours.

Reviewed content hints take priority. Migration V9 records review for an exercise and hint at a specific exercise version. Unreviewed imported hints are ineligible by default. Missing hints use lexical retrieval scoped to the current eligible exercise and skill, followed by structured Groq selection from chapter-specific scaffolds. The provider receives curated exercise text and candidate teaching prompts. Free-form concept questions stay in local retrieval and return an existing reviewed course explanation when grounded. Phase 2 callers continue to use hybrid retrieval by default.

## Run and verify

- Use the existing Compose application and Phase 2 overlay. It starts the practice service and routes workspace requests through the gateway. For an existing database, allow the user service to apply Flyway V9 before testing.
- Inject `GROQ_API_KEY` into Compose from the launch environment. Keep it out of source control. The default model is `openai/gpt-oss-20b`. The integration enforces a shared minimum interval of 15 seconds and a maximum of 60 calls per 24-hour window. It honors numeric `Retry-After` values on HTTP 429. Groq quotas are shared with other organization usage.
- Install both `apps/phase2/requirements.txt` and `apps/phase2/practice-requirements.txt` for the acceptance harness. Build Maven and the web app, then run `python -B -m pytest apps/phase2/tests -q` and `python -B scripts/phase1_acceptance.py --phase2 --browser`.
- The isolated suite provisions synthetic review records to exercise all three static hint levels. It checks skip prevention, replay, solution authorization, submission, and surrender. Normal CI runs without provider credentials.
- LangGraph state and model prompts stay out of external traces. Provider errors log the HTTP status only. Provider availability and scaffold relevance are separate checks from authorization and curriculum eligibility.
