# Working on AITutor

AITutor helps French-speaking Tronc commun BIOF students practise mathematics and receive evidence-based feedback. These instructions apply across the repository. Use [the quickstart](README.md) for setup and [the Makefile](Makefile) for runnable commands.

## Find the owner of a change

| Area | Responsibility |
| --- | --- |
| `apps/web/src/` | React and TypeScript student and management workflows. Route composition lives in `main.tsx`, authenticated requests in `session.ts`, and feature UI in modules such as `practice.tsx` and `feedback.tsx`. |
| `apps/api-gateway/`, `apps/user-service/`, `packages/auth-contract/` | Spring gateway routing and access checks, account and session lifecycle, and the shared token contract, respectively. |
| `apps/phase2/` | Python runtime services. Start with `curriculum.py`, `content.py`, `practice.py`, `tutor.py`, or `rag.py` for the relevant request. Grading rules, persistence, and event delivery already have separate modules. |
| `data-pipeline/` | Source extraction, normalization, curation, publication checks, and ingestion. Trace a transformation from its pipeline stage to its stored output. |
| `contracts/`, `infra/`, `scripts/` | Public OpenAPI contracts, Flyway migrations and Docker configuration, and cross-service acceptance journeys. |

## Structure and implementation

- Trace the normal entry point, its callers, and the nearest tests before editing. Keep the diff focused and preserve unrelated work in the checkout.
- Put a rule in the module that owns the decision. For example, implement mathematical equivalence in `grading_rules.py`, persist the outcome in `grading_store.py`, and render the returned outcome in the UI. Reuse existing functions when their semantics match.
- Keep request parsing, domain decisions, and external I/O distinguishable. Prefer a small pure function for a calculation and an explicit transaction for a state change. Introduce another layer when it removes concrete duplication or isolates a dependency that needs independent testing.
- Use domain names that distinguish an exercise version, submission revision, and rubric criterion. Use the existing request models and TypeScript types at boundaries. Follow `.editorconfig` and the surrounding formatter conventions.
- Keep student-facing text in French. Use the existing session client, query patterns, accessible labels, and pending, failure, and success states when extending a screen.
- For a public API change, update the corresponding OpenAPI file, handler, callers, and acceptance assertions together. Preserve existing clients and stored records during refactors. Make schema changes through a new versioned Flyway migration and check how it handles existing rows.

## Engineering best practices

- **Readability.** Name functions after the operation they perform. Keep the normal execution path easy to follow, and extract a helper when it gives a domain concept a clear name. Use comments to explain decisions a reader could otherwise undo, such as why a revision check must happen under a lock.
- **API boundaries.** Validate input shape, size, and allowed values before expensive work. Derive the acting user from the authenticated session. Build explicit response models for student endpoints so adding a database column cannot accidentally expose a solution or internal grading rule.
- **Database access.** Bind SQL values as parameters. Enforce uniqueness and revision checks in the database when concurrent requests can race. Keep external network calls outside write transactions where possible. For catalogue queries, fetch related rows in batches and bound the page size.
- **Errors and retries.** Catch specific failures where the caller can act on them. Preserve the underlying cause for diagnostics and return the established API error shape. Set timeouts on outbound calls. Retry transient failures only when repeating the operation is safe.
- **Worker delivery.** Acknowledge an event after its database effects commit. Use the existing outbox and replay protections for workflows spanning PostgreSQL and Kafka. Test the crash window between commit and acknowledgement by delivering the same event twice and checking the stored result.
- **Frontend state.** Give each value one owner. Keep remote data in the query cache, unsaved working in form state, and navigable selections in the route where appropriate. Include the resource identity in query keys and invalidate the affected data after a successful mutation.
- **Configuration and dependencies.** Read deployment-specific values from configuration. When introducing a setting, update the relevant example environment file and document its default or required value. Check existing libraries before adding a dependency, and update the owning manifest and lockfile together where a lockfile exists.
- **Regression tests.** For a bug fix, use the smallest case that reproduces the reported failure and confirm it fails before the fix when practical. Exercise real database or broker behavior when it is the subject of the test. For asynchronous assertions, wait for the expected state with a deadline.

## React UI and shadcn/ui

- **Adopt shadcn/ui for new interface work.** Work inside the existing Vite app in `apps/web`. On the first implementation, check for `components.json`. If absent, configure Tailwind and matching TypeScript and Vite import aliases, then initialize shadcn/ui in place using npm. Review the generated CSS against existing screens. Add the primitives the feature uses and commit their source, configuration, and lockfile together.
- **Separate primitives from features.** Keep reusable controls in the UI directory configured by shadcn. Compose them in feature components such as the exercise workspace. A shared button can own its size, focus ring, and variants. The practice feature owns the French action label, submission request, and pending state. Check local components before adding another from the registry.
- **Design around the learner's next action.** On an exercise screen, give the problem, written working, and submit action a clear reading order. Keep hints available beside the task and give surrender lower visual emphasis. Use headings, whitespace, and alignment to group related content. Add a card or badge only when it helps the learner interpret the content.
- **Use a consistent theme.** Map the paper, ink, surface, accent, and border colors in `src/style.css` to semantic shadcn tokens. Prefer shared component variants for repeated treatments. Check contrast for text, controls, and focus indicators. Pair grading colors with labels such as “Vérifié” or “À vérifier”.
- **Keep React behavior predictable.** Derive display values during render, handle user actions in event handlers, and reserve effects for synchronization with external systems. Use stable exercise, submission, or criterion identifiers as list keys so reordering feedback preserves the correct row and focus.
- **Make forms and overlays keyboard-accessible.** Use visible French labels, associate errors with their fields, and preserve entered working after a failed submission. Give icon-only controls accessible names. Use the configured shadcn dialog primitives with a title, a clear cancel action, and focus restoration for surrender confirmation.
- **Verify the rendered experience.** Run `make web-check` from the repository root and exercise the changed flow in a browser at 320 px and desktop width. Try long French labels, a wide KaTeX expression, and keyboard-only navigation. Keep equation overflow local to the equation. For grading changes, verify that pending, provisional, and final feedback are distinguishable and that polling preserves focus and typed input.

## Invariants to preserve

- Enforce roles and record ownership server-side. Keep credentials, tokens, and student working out of logs. Grading messages carry identifiers and revision information so the worker can load the evidence from PostgreSQL.
- Accepting an attempt pins the exercise and rubric versions. Keep submission storage, attempt counting, and grading enqueue in the same transaction. A retry must count once, an old delivery must respect the current revision, and surrender must leave mastery unchanged.
- Finalized grading updates mastery once per submission. Preserve the distinction between verified mathematics and inconclusive evidence. Narrative advice may explain a result; numeric marks follow the grading rules and authorized review. See the [grading workflow](docs/supporting/PHASE4.md).
- Keep reviewed publication checks on the path to student-visible exercises and retrieval. A second catalogue seed against the same database must preserve identities and avoid duplicate content.

## Verify the behavior you changed

| Change | Starting check |
| --- | --- |
| Java authentication or gateway | `make jvm-check` |
| Web UI | `make web-check`, then exercise the affected browser journey for interaction changes |
| Practice, grading, curriculum, or retrieval | `python -B -m pytest apps/phase2/tests -q` |
| Ingestion or publication | `make pipeline-test`; use a disposable database for storage integration tests |
| Cross-service behavior | `make check`, then `make acceptance` with the quickstart dependencies installed |

Add a focused regression case when existing coverage would miss the failure. For asynchronous work, assert the observable result, such as a criterion score appearing after submission. For startup or seed changes, exercise a fresh isolated stack and a second run against the same volumes. Keep destructive test cleanup confined to the disposable Compose project.

In the handoff, report the behavior changed, the checks actually run, and any skipped or blocked verification. Distinguish a passing focused test from a passing full acceptance run.
